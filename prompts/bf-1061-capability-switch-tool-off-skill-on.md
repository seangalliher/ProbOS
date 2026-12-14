# BF-1061: the Captain's capability switch stores the decision it shows (tool Off removes access; a skill On after Off returns to the effective set) (#2146)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-13
**Revised by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-14 (round-1 review F1-F4; see Revision 2 at the end)
**Owning issue:** #2146 (filed by the HXI lane from its AD-1312 S4 consult). Severity **High**; reach **ordinary** (one click on Personnel's capability panel, no injection). Owner: the main lane.
**Base read:** main `3534964c5de2188be6169def1827515e539cfce7`. Every line number below is of that commit. Main has since moved to `3e6b69d4` (a test-only merge): `git diff --stat 3534964c 3e6b69d4 -- src docs/development/capability-affordance-layer.md tests/test_ad1195_event_persistence_contract.py` prints nothing, so every anchor holds there too.
**Number:** BF-1061, allocated by the orchestrator at 01:25Z (git subjects max BF-1051; issue titles, all states, max BF-1057; `prompts/bf-*.md` across worktrees max BF-1060). Re-checked here: no file in this worktree and no issue title (`gh issue list --state all --search "BF-1061 in:title"` returned `[]`) names BF-1061.
**Status:** ready to build. **Dependencies:** none.
**Estimated tests:** 23 new test functions (23 collected) in `tests/test_bf1061_capability_switch_effect.py`. No existing test is edited (section 5 says why each keeps its meaning).
**Scope:** one slice, one commit plus the trackers. Files: `src/probos/routers/agents.py`, `docs/development/capability-affordance-layer.md`, the new test file, `PROGRESS.md`, `DECISIONS.md` and the regenerated ledger pair. No UI change, no new route, no store or schema change, no event-persistence change, no OSS/commercial boundary change. **Skills:** this BF fixes the stored decision and the catalog's per-agent effective set (`effective_entries_for_agent`, read by Personnel and onboarding). The runtime skill loaders do not read that set, before or after this BF; that is a separate issue (D7).
**Classification:** inside the Delegated AD Execution envelope. The change makes an authority control store the decision it shows, and for tools enforce it: it strengthens a control (section 3, D6).

`Design: holds: the two other off-switches over the same store already restrict at NONE (mcp_servers.py:1054-1055, ard.py:402-403), AD-909's documented off-switch is a NONE restriction (crew.py:413-416, finalize.py:955-957), the route's own capability branch already writes one new row per switch and revokes the rest (agents.py:1854-1863), the readers of raw grant rows (agentic_dispatch.py:3161-3169, capability_triage.py:139-142 and 158-163, routers/tools.py:76-80) agree with the registry only if Off also revokes the grants, and the store row is the only permanent record of a switch (the event is not persisted, event_persistence.py:118-119 and :184; events.db prunes at 7 days, config_models/core.py:148), so every switch writes its own row (round 1, F1).`

## 1. Problem

`POST /api/agent/{agent_id}/capabilities/set` (AD-983b, `agents.py:1801-1889`) is the write behind the On/Off switches in Personnel (`CapabilityPanel.tsx:89-102`, `:258-271`). Two of its cells do not do what the switch shows, by reading on `3534964c`:

1. **Tool, Off.** The route issues a restriction at `ToolPermission.READ` (`agents.py:1829-1831`). `ToolRegistry.resolve_permission` lets a restriction only *lower* to its own level (`registry.py:332-335`), and a tool with no rank matrix starts at READ (`registry.py:324-326`). So Off leaves a READ-for-all tool at READ, and lowers a matrix-WRITE tool to READ. Off never removes access.
2. **Skill, On after Off.** The route inserts one more grant and revokes nothing (`agents.py:1841-1844`; `SkillGrantStore.issue_grant` only inserts, `skill_grants.py:132-178`). `effective_entries_for_agent` removes every restricted skill after adding the granted ones (`skill_catalog.py:395-406`, "a restriction wins over a default"), so the earlier Off stays in force in the effective set.
3. **Stacking (by reading; not named in the issue).** Neither branch revokes anything, so the stores accumulate opposite rows. For tools the outcome then depends on the order of the rows (`registry.py:331-339` applies them in cache order), and the readers that look at raw grant rows disagree with the registry: the offered tool list (`agentic_dispatch.py:3161-3169`), triage's own-grant and peer-precedent checks (`capability_triage.py:139-142`, `:158-163`), the Ship's Locker `held_by` map (`routers/tools.py:76-80`) and the certification count (`crew.py:139`) all count a grant that a later Off was meant to cancel.

The event (`CAPABILITY_ACCESS_RESOLVED`, live dispatch only: D5) says `captain_restricted` or `captain_granted` whatever the effect (`agents.py:1866-1876`).

**Evidence status.** Confirmed by reading every anchor above on `3534964c`, and by the orchestrator's red-first run of v2 (Revision 1, item 3: T1 fails on main with `READ == NONE`). The v3 red-first expectation is in section 5.

## 2. Solution

Each switch writes **one new row that carries the Captain's reason**, then soft-revokes the rows it supersedes for that (agent, item). That is the capability branch's rule (`agents.py:1854-1863`), with one refinement for tools:

- **Off** writes a restriction (for a tool at `NONE`) and supersedes every earlier active row, grant or restriction.
- **On** writes a standing grant (for a tool at `READ`) and supersedes every active restriction and every grant that is not above the new one: for a skill every earlier grant (the route is the only writer of skill rows, A3); for a tool every grant at `NONE`, `OBSERVE` or `READ`, standing or timed. A tool grant above `READ` (a Tool Certifications WRITE grant) is kept, so On never lowers access.
- The new row is written **before** the superseded rows are revoked, so a failed revoke on Off leaves the new restriction active: the skill is out of the effective set (a restriction wins over a grant whatever the row order, `skill_catalog.py:404-406`; T17), and the tool reads NONE in the running process (the new row is last in the registry's cache; T16). After a store reopen the tool's level depends on row order (D3, blind spot 1, follow-up 1). The route answers 500 (Tier 3, propagate: authority data). No claim is made for a failed On (D3).
- **The store rows are the durable record** (D5): the new row holds the reason, `issued_by="captain"` and `issued_at`; in the on-disk stores production opens, each superseded row keeps its own reason and gains `revoked_at` (a DB-less store keeps no revoked row, D5). The event is not persisted (AD-1195 grandfathered); it keeps its two `resolution` values and adds the new row's id and the revoked ids for live listeners.

**Active rows after a switch** (for that agent and item): Off, exactly one (the restriction); skill On, exactly one (the grant); tool On, the new READ grant plus every grant above READ that was already active (two certification WRITE grants stay two, and Personnel's GET lists each row).

All of it is in the route, through the stores' existing public methods (`get_active_grants_sync`, `issue_grant`, `revoke_grant`) and the public `permission_includes` (`protocol.py:53-58`). A small module helper, `_revoke_superseded`, serves the three branches.

**Heavier designs rejected (one line each):**
- A distinct "disabled" marker (a new column or permission value): a schema change, a migration and a new rule in every reader of `is_restriction`, when NONE already means "no access" to all of them.
- A startup migration of existing READ restrictions to NONE: the only marker of a Personnel Off is UI reason text (`CapabilityPanel.tsx:98`), which a console or `/tool-access` restriction can also carry; a boot-time rewrite would silently remove access the crew uses today (D4).
- A base-aware On ("grant only where the base does not give access", the issue's direction): needs the executor's exact rank and department (the route's `_rank_dept_for_agent` degrades to `(None, None)`, `agents.py:1221-1239`), would make a tool vanish from Personnel (its tool list is built from rows only, `agents.py:1264`), and would leave the decision's reason in no row. A grant never lowers access (`registry.py:336-339`, `skill_catalog.py:398-403`), so an unconditional standing grant is harmless.
- Making `resolve_permission` order-independent: the right long-term repair for other writers (follow-up 1), but it changes a resolver with dozens of callers; this BF removes the ambiguity for the switch's own rows.
- Promoting `CAPABILITY_ACCESS_RESOLVED` to DURABLE (the round-1 reviewer's suggested fix for F1): considered, deferred (follow-up 5). events.db prunes at `retention_days=7` and `max_rows=100_000` (`config_models/core.py:148-149`, `runtime.py:4205-4207`), so it cannot hold a Captain decision the way main's permanent grant row did; the store row can. Ranking in Revision 2.
- Extending the switch to the runtime skill loaders: a separate surface of at least eight call sites in six modules (D7, A9); its own issue.

## 3. Decisions

**D1. The Off semantic for a tool: a restriction at `NONE`, after which every earlier active row for (agent, tool) is revoked (option B).**

| Option | Correctness | Safety | Compatibility | Fit | Reversibility | Validation cost |
|---|---|---|---|---|---|---|
| **A.** Restriction at `NONE` only | Correct in the registry while the restriction is the last row; a grant written later (an approved triage grant, `capability_triage.py:872-878`) lifts it | Grant-row readers still see the old grant: the tool stays offered and counts as triage peer precedent | No schema change | Matches AD-909 and the MCP/ARD switches | One On revokes it | Low |
| **B. (chosen)** Restriction at `NONE` + revoke every earlier row | Correct in the registry and in every grant-row reader; one row, so cache order cannot matter for the switch's own rows | Removes the offered tool, the triage precedent and the `held_by` entry with the access | No schema change; old rows superseded on the next switch | Same rule as the capability branch (`agents.py:1854-1863`) | Soft revoke (`permissions.py:162-176`, the row and its reason kept on disk); a later On restores READ, not a revoked WRITE grant (blind spot 4) | Low |
| C. A distinct disabled marker | Correct only once every reader learns it | Each reader that misses it is a hole | Schema change and migration | New concept beside `is_restriction` | Same | High |
| D. Revoke grants only, no restriction | Wrong: a READ-for-all tool stays at READ | No | n/a | n/a | n/a | n/a |

Every reader of a tool's effective permission agrees with B. Enumerated (A4, A5): the executor gate and all `check_permission` callers go through `resolve_permission` (`registry.py:343-360`, `:419`), which returns NONE; `tools/context.py:76-100`, `commands_tool_access.py:272` and `self_telemetry_domains.py:192` call the same resolver; the readers of raw rows (`agentic_dispatch.py:3166`, `capability_triage.py:141` and `:159`, `routers/tools.py:79`, `crew.py:139`) see no grant once B revokes it. The round-1 reviewer found four more raw readers (`agent_work.py`, `swe_harness/result_offload.py`, `mcp_workbench.py`, the live-source read in `crew_verifier.py`) and ran them: they agree with a NONE restriction (not re-read here). The Tool Certifications console (AD-894/AD-909a, `crew.py:370-461`) lists the one NONE restriction and can revoke it by id; its own Restrict verb is unchanged. The ARD and MCP readers (`federation/ard/access.py:53-58`, `mcp_bridge/access.py:47-62`) read only `ard:`/`mcp:` composite ids. Commissioning skips any (agent, tool) with an active row (`commissioning.py:139-143`), so a re-commission does not undo the Off.

**D2. The On semantic, for a tool and for a skill.** Write one new standing grant carrying the reason (for a tool at READ), then revoke every active restriction for (agent, item) and every grant that is not above the new one.
- Tool: revoke every row with `is_restriction` or `not permission_includes(permission, WRITE)`, i.e. restrictions at any level and grants at NONE, OBSERVE or READ, standing or timed (the chat grant path sets `expires_at`, `chat.py:1394-1405`). Grants at WRITE or FULL are kept.
- Skill: revoke every earlier row. Skill rows have no level, and the route is their only writer (A3), so nothing above the new grant exists.
- **Why a new row every time (round 1, F1).** v2 reused an existing standing grant, so an On over a stored restriction wrote no row and the new decision's reason lived only in the event, which is not persisted (D5). The reviewer measured it on SQLite: main `stored_rows=3 current_decision_reason_rows=1`, v2 `2` and `0`. Main wrote a new row on every On; v3 does too, and revokes what it supersedes. `grant_id` is again always the row this request wrote, as on main.
- **Why revoke grants up to READ.** So a repeated On holds one READ row (T6), a stacked legacy pair collapses (T20), and the readers of raw rows see one decision. Replacing a timed or OBSERVE grant by a standing READ grant gives the same or more access, and main's On already added a standing READ grant beside them.

**The four cells** (rows are for the given agent and item only):

| Cell | Stored rows after | Effective outcome | Event (live only) | Response |
|---|---|---|---|---|
| Tool Off | one new restriction at `none`; every earlier row soft-revoked | `resolve_permission` = NONE (unless a scope layer already gave NONE); the executor refuses the tool (reviewer, round 1, P1) | `captain_restricted`, `grant_id` = the new row, `revoked_grant_ids` = the earlier rows | unchanged keys; `grant_id` = the new restriction |
| Tool On | one new standing grant at `read`; every restriction and every grant at or below `read` soft-revoked; grants above `read` kept | max(base, kept grants above read, READ), unless a scope layer (`registry.py:296-315`) gives NONE | `captain_granted`, as above | unchanged keys; `grant_id` = the new grant |
| Skill Off | one new restriction; every earlier row soft-revoked | not in `effective_entries_for_agent` (Personnel, onboarding; not the runtime loaders, D7) | `captain_restricted`, as above | unchanged keys; `grant_id` = the new restriction |
| Skill On | one new standing grant; every earlier row soft-revoked | in `effective_entries_for_agent` (same caveat, D7) | `captain_granted`, as above | unchanged keys; `grant_id` = the new grant |

The capability branch is unchanged in behaviour: it still revokes every active decision and then issues one (`agents.py:1854-1863`); it now reports the revoked ids through the same helper.

**D3. Write order.** The new row first, then the revocations. A store exception propagates (500), as today. Off with a failed revoke leaves the new NONE restriction among the active rows, after the earlier rows in the cache, so the registry returns NONE (T16, a DB-less store, in the running process) and the catalog drops the skill (T17). After a store reopen the cache order follows `_load_cache`, which has no `ORDER BY` (`permissions.py:88-90`): the round-2 reviewer measured a failed Off over an earlier timed WRITE grant reading `none` in the process and `write` after a reopen (blind spot 1's row-order dependence; a regression case for follow-up 1). A skill stays off after a reopen too, by reading (a restriction wins whatever the row order, `skill_catalog.py:404-406`); no test reopens it. On's order is not pinned by a test (SV3), and no outcome is claimed for a failed On: what stays active beside the new grant depends on which earlier rows existed and which revocation failed (round 3 measured a skill back in the effective set with no earlier restriction, and out of it with one). The route answers 500.

**D4. Rows already stored: read as today; the next switch on the item supersedes them. No migration.**
- **C1. An old tool Off (a READ restriction).** Until the Captain switches the item, the registry still returns READ for it, as today. The capabilities GET returns its row with `granted: false`, `source: "restriction"`, `permission: "read"` (`agents.py:1264-1277`); Personnel's editor row draws it **Off**, `restricted` (`CapabilityPanel.tsx:150`, `:161`), as it draws a NONE restriction (round 3 measured the two rows identical). Its switch offers On (`CapabilityPanel.tsx:259`). An On revokes it and writes one READ grant (T11); a later Off then removes access (T4). An Off posted directly (the console, or a future draft) revokes it and writes NONE (T12). To make such an item truly off from Personnel, the Captain clicks On, then Off. The vessel's data was not read, so whether any such row exists is unknown (follow-up 2).
- **C2. An old tool Off then On (a READ restriction and a READ grant).** Personnel lists two rows for the same tool today (one Off, one On), because the tool list is built per row. The next switch collapses them to one row: Off gives NONE (T13), On gives one new READ grant (T20, on disk).
- **C3. An old skill Off then On (a restriction and a grant).** Today the skill is out of the effective set: the GET returns it with `granted: false`, `source: "restriction"` (`agents.py:1308-1320`), and Personnel's editor row draws it Off, `restricted` (`CapabilityPanel.tsx:161`). The first new On writes a new grant and revokes both old rows; the skill is back in the effective set (T14, T23).
- The request and response shapes do not change (keys `agent_id`, `kind`, `id`, `enabled`, `grant_id`; `grant_id` is always a string, and always the row this request wrote). The HXI lane's AD-1312 S4 drafts reword after this lands.

**D5. The durable record is the store; the event is live-only and adds two keys.**
- **Durable.** Every switch writes one new row with `reason`, `issued_by="captain"` and `issued_at`, and soft-revokes the superseded rows, which keep their own reason and gain `revoked_at` (`permissions.py:162-176`, `skill_grants.py:180-193`). Production opens both stores on disk (`startup/communication.py:767-769`, `:877-879`). A DB-less store (`db_path=""`, the rig of T1-T18 and T21) keeps no revoked row: its `list_grants(active_only=False)` returns its cache of active rows (`permissions.py:205-206`, `skill_grants.py:219-220`; round 2, F7). T20 and T23 call the route over on-disk stores, reopen them and read every row with the public `list_grants(active_only=False)` (`permissions.py:203-217`, `skill_grants.py:217`). The store links a decision to the rows it revoked only by agent, item and time (`revoked_at` is within the same request as the new row's `issued_at`), not by a key.
- **The event is not persisted.** `CAPABILITY_ACCESS_RESOLVED` is in the AD-1195 `GRANDFATHERED` snapshot (`event_persistence.py:118-119`, `:184`), not in `DECLARATIONS`, so `is_routed` is false (`:477-479`) and `DurableEventRouter` never writes it; it is live dispatch only, on main and after this BF. Its one producer is this route (A8). v2's sentence "event_persistence.py:184 persists the payload whole" was false and is withdrawn.
- **Event payload.** `resolution` stays `captain_granted` / `captain_restricted`: after D1-D2 it states the stored decision exactly, and the effect agrees except where a scope layer that comes before the Captain layer already decides (a disabled tool, a department scope, `restricted_to`; `registry.py:296-315`), which no switch has ever changed. The route does not compute an `effective` field: the executor's rank and department are not reliably available in the route (`agents.py:1221-1239`), and a wrong one would be a false record. Added: `grant_id` (the new row) and `revoked_grant_ids` (the rows this switch soft-revoked), for live listeners. No subscriber reads payload keys (A1), so the two keys are additive and safe.

**D6. Classification and severity.**
- **Strengthens a control.** A tool Off now removes the access it shows as removed (the executor refuses it); a tool On after Off restores the access it shows; a skill switch now leaves the catalog's per-agent effective set as shown. No actor gains a path: the route, its authentication and its callers are unchanged.
- **The "Still requires the Captain" list, examined.** (a) *Irreversible or destructive production-data operation:* no. Revocation is a soft revoke that keeps the row and its reason in the on-disk stores production opens (`permissions.py:162-176`, `skill_grants.py:180-193`), and it happens only when the Captain switches. (b) *Weakening a control:* no for Off, which removes strictly more access. On revokes restrictions written by other Captain surfaces for the same item (the console's Restrict, `crew.py:433-438`, and `/tool-access restrict`, `commands_tool_access.py:144-150`). On a matrix-WRITE tool that a cap held at READ, an On now restores WRITE. This is the Captain's own decision on the same item, recorded in the new row. Every writer of a tool restriction for a non-composite id is a Captain surface (A4), and the capability branch has done the same since AD-1007. On also revokes grants at or below READ (a commission READ grant, a timed READ chat grant) and replaces them with the Captain's standing READ grant: the access is the same or higher, and main's On already added a standing READ grant beside them. (c) *Breaking a compatibility promise:* no. The shapes are unchanged, `grant_id` is the written row as on main, and stored rows read as before until the next switch (D4). An Off switch that read Off but left READ access was a false report, not a promise. No other condition applies.
- **Severity High** (as filed): an authority control reports a state it does not enforce, and the false state is the restrictive one. **Reach ordinary:** one click in Personnel.

**D7. Skills: what this BF changes, and what it does not (round 1, F2).** The skill switch writes `skill_access_grants` rows, and the only reader that layers them on the defaults is `effective_entries_for_agent` (`skill_catalog.py:362-406`), which `agent_onboarding.py:235` and Personnel's GET (`agents.py:1294`) call (A9). The runtime skill loaders read department and rank, or nothing: `UseSkillTool.invoke` builds its visible set with `catalog.list_entries(department=..., min_rank=...)` (`use_skill_tool.py:114`) and serves any catalog entry when that set is empty (`:126-133`); `find_triggered_skills` filters by department and rank (`skill_catalog.py:476-480`; callers `cognitive_agent.py:6654`, `:6725`); `find_by_intent` has no agent filter (`skill_catalog.py:438`; callers `cognitive_agent.py:8391`, `skill_bridge.py:237`); `get_descriptions` uses `list_entries` (`skill_catalog.py:418`; callers `acm.py:537`, `proactive.py:2753`, `standing_orders.py:529`); `skill_bridge.py:108` builds the profile from `list_entries`. The round-1 reviewer ran route -> Personnel GET -> `ToolExecutor.invoke("use_skill", ...)` on disk: an engineering skill switched Off then On reads granted in Personnel and `use_skill` answers `found: false`; a science skill switched Off is out of the effective set and `use_skill` still returns its instructions. So a skill switch has no runtime effect, on main and after this BF. **Decision: split.** This BF keeps the stored decision and the effective set, which #2146 named (its directions test `effective_entries_for_agent`); the runtime loaders become their own issue (text in Revision 2). It is still worth shipping now: Personnel and onboarding then read a true, unstacked decision, and the loader fix will read exactly this effective set, so it needs these rows first. No claim of this BF says a skill switched On is usable at runtime.

## 4. Consumers

| Consumer | Reads | After this change |
|---|---|---|
| Personnel `CapabilityPanel.tsx` | `GET .../capabilities` rows; response `ok` only (`:89-102`, `:263-270`) | On a fresh load (`GET /api/agent/{id}/capabilities`) the payload carries the stored decision: a tool switched Off is one row with `granted: false`, `source: "restriction"`, `permission: "none"`; a tool switched On is one row with `granted: true`, `source: "grant"`, `permission: "read"`, plus one row per kept grant above read; stacked duplicates are gone after the next switch. The editor row (`CapabilityRow`, `:130-164`) draws `On`/`Off`, the name, the origin and `granted`/`restricted`, no permission level. Right after a switch, before a reload, the panel only flips `granted` (`:262`); its success handler does not refetch, so the provenance label and the row list stay as last loaded (`:258-271`, unchanged; follow-up 7). The optimistic toggle and its revert are unchanged |
| `GET /api/agent/{id}/capabilities` (`agents.py:1242-1320`) | active rows of both stores; skills through `effective_entries_for_agent` (`:1294`) | Unchanged code; fewer, unambiguous rows |
| Executor and every `check_permission` caller | `resolve_permission` | NONE after Off |
| `agentic_dispatch.py:3161-3169` offered tools | non-restriction tool rows | The tool is no longer offered after Off |
| `capability_triage.py:139-142`, `:158-163` | non-restriction tool rows | No own-grant or peer precedent from a switched-off grant |
| `routers/tools.py:76-87` Ship's Locker `held_by`, `crew.py:139` count | non-restriction rows | Agree with the switch |
| `agent_work.py`, `swe_harness/result_offload.py`, `mcp_workbench.py`, `crew_verifier.py` (live-source read) | tool rows or the resolver | Agree with a NONE restriction (round-1 reviewer, run; not re-read here) |
| Tool Certifications console (`crew.py:370-461`) | all active tool rows | Lists the switched item's rows; Restrict and revoke unchanged |
| `commissioning.py:139-143` | any active row | Still skips; an Off survives re-commission |
| `agent_onboarding.py:235` | `effective_entries_for_agent` | Follows the skill switch |
| Runtime skill loaders (`use_skill_tool.py:114`, `cognitive_agent.py:6654/6725/8391`, `skill_bridge.py:108/237`, `get_descriptions` callers) | department and rank, or no filter | **Unchanged; do not follow the skill switch** (D7, separate issue) |
| `event_persistence.py:184` (`GRANDFATHERED`) | the member name | Unchanged: the event stays live-only (D5) |
| Live listeners of `CAPABILITY_ACCESS_RESOLVED` | event payload | None read its keys (A1); two additive keys |
| AD-1312 S4 drafts (HXI lane) | today's behaviour, quoted | Reword after merge (noted on #1366 and #2146 by the orchestrator) |

## 5. Tests

New file `tests/test_bf1061_capability_switch_effect.py` (P-NEW-1), 23 functions. T1-T18 and T21 go through `create_app` with a `TestClient` over the real `ToolRegistry` (three registered stub tools), a DB-less `ToolPermissionStore` bound to it, the real `CognitiveSkillCatalog` over on-disk `SKILL.md` files and a DB-less `SkillGrantStore`. This is the rig of `test_ad983b_capability_enablement.py:193-236`, plus a real tool registry. T19, T20 and T23 call the route function over on-disk stores and reopen them; T22 drives the helper over an on-disk store. Each test asserts the effective outcome first, then the rows.

| # | Test | Cell | Red on main |
|---|---|---|---|
| T1 | `test_tool_off_removes_read_for_all_access` | tool Off, no matrix | yes |
| T2 | `test_tool_off_removes_matrix_write_access` | tool Off, matrix WRITE | yes |
| T3 | `test_tool_off_revokes_every_earlier_row` | tool Off over commission and WRITE grants and a cap | yes |
| T4 | `test_tool_off_then_on_restores_read` | tool Off then On | yes |
| T5 | `test_tool_on_keeps_a_write_grant_and_lifts_a_cap` | tool On, WRITE grant kept | yes |
| T6 | `test_tool_on_twice_leaves_one_read_grant_where_the_base_gives_none` | tool On, base NONE, repeated | yes |
| T7 | `test_tool_on_supersedes_an_observe_grant` | tool On, below-READ grant | yes |
| T8 | `test_tool_on_supersedes_an_expiring_read_grant` | tool On, timed grant | yes |
| T9 | `test_skill_off_then_on_returns_a_default_skill_to_the_effective_set` | skill Off, On | yes |
| T10 | `test_skill_on_off_on_for_a_skill_outside_the_defaults` | skill On, Off, On | yes |
| T11 | `test_stored_read_restriction_shows_off_at_read_then_on_holds_one_grant` | C1 + On | yes |
| T12 | `test_stored_read_restriction_then_off_removes_access` | C1 + Off | yes |
| T13 | `test_stored_stacked_tool_rows_collapse_on_the_next_off` | C2 + Off | yes |
| T14 | `test_stored_stacked_skill_rows_on_returns_the_skill_to_the_effective_set` | C3 + On | yes |
| T15 | `test_live_event_names_the_decision_row_and_the_revoked_rows` | D5 payload | yes |
| T16 | `test_tool_off_writes_the_restriction_before_revoking` | D3, tool | yes |
| T17 | `test_skill_off_writes_the_restriction_before_revoking` | D3, skill | yes |
| T18 | `test_unknown_tool_is_404_and_writes_nothing` | guard | no (preservation) |
| T19 | `test_tool_off_holds_after_a_restart` | persisted Off | yes |
| T20 | `test_tool_on_writes_a_reasoned_row_that_survives_a_restart` | C2 + On, on disk, reason | yes |
| T21 | `test_tool_on_lifts_a_write_cap_and_keeps_a_full_grant` | tool On, restriction above READ | yes |
| T22 | `test_revoke_superseded_skips_a_row_already_revoked_on_disk` | F4, helper | yes (the helper does not exist on main: an in-function `ImportError`) |
| T23 | `test_skill_on_writes_a_reasoned_row_that_survives_a_restart` | C3 + On, on disk, reason | yes |

**Red-first expectation against main's `src/`:** 22 red (all but T18), 1 green (T18). T22 is red only because the helper is new; its import is inside the function, so the file still collects. The orchestrator runs it. A different count is a finding to report, not to adjust.

**Optional regression check against v2's emit (`D:\ProbOS-worktrees\b19-r1`):** 8 red (T5, T6, T7, T8, T14, T20, T21, T23: each asserts the new row or the revoked grant that v2's reuse omitted), 15 green. It shows the suite now sees the F1 class.

**Existing tests: none edited, none change meaning.**
- `test_post_set_skill_grant_then_restrict` (`test_ad983b_capability_enablement.py:255-274`) asserts that a grant row exists after an On of `eng-skill` and a restriction row after an Off of `science-skill`. Both items start with no rows, so D1-D2 write exactly those rows; it still passes and still means what it says (rows written). T9-T10 add the effect it does not assert.
- `test_restriction_removes_a_default_skill` (`:165-175`) drives the catalog, not the route: unchanged.
- `test_set_capability_*` (`test_ad1007_capability_gate.py:138-170`) drive the capability branch, whose calls are the same (`_revoke_superseded` makes the same `revoke_grant` calls in the same order); `test_set_capability_revokes_opposite_first` is M18's killer.
- The AD-1195 contract tests (`test_ad1195_event_persistence_contract.py` and siblings) are not touched: `event_persistence.py` does not change.
- No test posts `"kind": "tool"` today (A2).

**Focused command** (Builder, after the slice). It lists every test file that names the route, the two stores or the two resolvers (A7), plus the route's GET consumers and the event-persistence contract:

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1061_capability_switch_effect.py tests/test_ad983b_capability_enablement.py tests/test_ad1007_capability_gate.py tests/test_ad1006_capability_serves.py tests/test_ad1000a_capability_provenance.py tests/test_ad648_post_capability_profiles.py tests/test_capability.py tests/test_ad1195_event_persistence_contract.py tests/test_ad423b_tool_permissions.py tests/test_ad894_tool_cert_api.py tests/test_ad909_mesh_intent_catalog.py tests/test_ad1001_ships_locker.py tests/test_ad1005_intent_grants.py tests/test_ad888_skill_tool_resolver.py tests/test_ad889_commission_chain.py tests/test_bf906_acm_commissioning.py tests/test_bf917_template_skills_and_recommission.py tests/test_cognitive_skill_596b.py tests/test_ad854_capability_triage.py tests/test_ad1194_unified_capability_triage.py tests/test_ad1211_approval_fulfils_every_kind.py tests/test_ad1213_delegated_approvals.py tests/test_ad720b_chat_tool_grant.py tests/test_ad856_agentic_dispatch.py tests/test_ad859a_agentic_executor.py tests/test_ad1019_mcp_enablement.py tests/test_ad1019b_router_access.py tests/test_ad1019b_department_grants.py tests/test_ad1019c_workbench.py tests/test_ad1019e_mcp_authoring.py tests/test_ad1048_ard_access.py tests/test_ad1049_ard_adoption.py tests/test_ad1068_use_skill_tool.py tests/test_ad1066_code_execution_tool.py tests/test_ad1072_agentic_tools.py tests/test_ad1125_room_bound_execution.py tests/test_ad1126_verified_finalization.py tests/test_ad1129_eventlog_query_tool.py tests/test_ad1139_oracle_query_tool.py tests/test_ad1140_publish_finding.py tests/test_ad1153_browser_agentic_loop.py tests/test_ad1155_loop_until_done.py tests/test_ad1174_live_tool_progress.py tests/test_ad1189_deferred_tool_schemas.py tests/test_ad1190_delegation_tree_budget.py tests/test_ad1191_delegation_wire.py tests/test_ad1192_owned_steps_dm.py tests/test_ad1192_owned_steps_finalization.py tests/test_ad1200_repository_instruction_wire.py tests/test_ad1205_fault_paths.py tests/test_ad1208_cost_bounded_turns.py tests/test_ad1224_durable_tool_start.py tests/test_ad1239_mcp_before_the_browser.py tests/test_ad1240_tool_result_delivery.py tests/test_ad1241_mcp_offer_budget.py tests/test_ad1246_long_run_promotion.py tests/test_ad1257_defect_follows_failure.py tests/test_ad1258_self_knowledge.py tests/test_ad1260_wellness_domain.py tests/test_ad1261_authority_domain.py tests/test_ad1320_agentic_budget_awareness.py tests/test_ad1323_continue_extension_seam.py tests/test_ad1328_s2c_park_and_scope.py tests/test_ad1328_s2c_resume_seam.py tests/test_ad1343_stop_seam_inventory.py tests/test_ad1347_s1_agent_work.py tests/test_ad1347_s3_execution.py tests/test_ad1378_s0_e2e.py tests/test_ad628i_drill_query_tool.py tests/test_bf1015_s1_read_record.py tests/test_bf1015_s2_cut_notices.py tests/test_bf1015_s3_finish_paged_read.py tests/test_bf690_browser_offer_schema.py tests/test_bf751_egress_allowlist.py tests/test_bf754_mcp_callable_definitions.py tests/test_bf755_mid_turn_tool_discovery.py tests/test_bf878_settled_request_resumes_the_item.py tests/test_bf900_dispatch_claim_keeps_the_park.py tests/test_issue1417_run_python_child_ownership.py -q -n 0
```

The stores and resolvers are not edited, so all but the first eight files run unchanged code; they are listed because the request asks for every file that names them. `tests/fixtures/crew_template_world.py`, `consulted_evidence_bridge.py`, `ad1174_progress_bridge.py` and `tests/ablation/sigma_rig.py` name a store too; they are support modules, run by the suites above.

## 6. Implementation

### Section 1: `src/probos/routers/agents.py`

**P-AGT-1** (`:1797-1801`, a module helper before the route)

SEARCH:
```python
        "model": model,
    }


@router.post("/{agent_id}/capabilities/set")
```
REPLACE:
```python
        "model": model,
    }


async def _revoke_superseded(store: Any, rows: list[Any]) -> list[str]:
    """BF-1061: soft-revoke the rows a Captain switch supersedes; return the ids revoked.

    ``store`` is a ``ToolPermissionStore``, ``SkillGrantStore`` or
    ``IntentGrantStore``; each has ``revoke_grant(grant_id) -> bool`` and keeps
    the revoked row for audit. With an on-disk store, a row another writer
    revoked first returns ``False`` and is not reported. A DB-less store
    (``db_path=""``) answers ``True`` for any id, so there an already-revoked
    row is reported. A store exception propagates (Tier 3).
    """
    revoked: list[str] = []
    for row in rows:
        if await store.revoke_grant(row.id):
            revoked.append(row.id)
    return revoked


@router.post("/{agent_id}/capabilities/set")
```

**P-AGT-2** (`:1807-1813`, the route docstring)

SEARCH:
```python
    """AD-983b: Captain enables/disables a tool or cognitive skill on an agent.

    ``enabled=True`` issues a grant; ``enabled=False`` issues a restriction
    (which overrides a role/department default). Audit-logged via
    ``CAPABILITY_ACCESS_RESOLVED``. The generalization of the AD-982 vision
    ``set`` endpoint to the full tool/skill set.
    """
```
REPLACE:
```python
    """AD-983b: Captain enables/disables a tool or cognitive skill on an agent.

    BF-1061: each switch writes one new row that carries the reason, then
    soft-revokes the rows it supersedes, so the stored decision is what the
    switch shows. Off is a restriction (for a tool at ``none``, the AD-909
    off-switch) and supersedes every earlier grant or restriction for the
    item. On is a standing grant (for a tool at ``read``) and supersedes every
    restriction and every grant not above it; a tool grant above ``read`` is
    kept, so On never lowers access. The new row is written before the
    revocations, and ``grant_id`` is that row. The store rows are the durable
    record; ``CAPABILITY_ACCESS_RESOLVED`` (live dispatch only: AD-1195
    grandfathered) also names the new row and the revoked rows. For a skill
    the switch sets the per-agent effective set (``effective_entries_for_agent``).
    The generalization of the AD-982 vision ``set`` endpoint to the full
    tool/skill set.
    """
```

**P-AGT-3** (`:1828-1845`, the tool and skill branches)

SEARCH:
```python
        from probos.tools.protocol import ToolPermission
        grant = await perms.issue_grant(
            agent_id, req.id, ToolPermission.READ,
            is_restriction=not req.enabled, reason=reason, issued_by="captain",
        )
        grant_id = grant.id
    elif req.kind == "skill":
        grant_store = getattr(runtime, "skill_grant_store", None)
        if grant_store is None:
            raise HTTPException(status_code=503, detail="skill_grant_store_unavailable")
        catalog = getattr(runtime, "cognitive_skill_catalog", None)
        if catalog is not None and catalog.get_entry(req.id) is None:
            raise HTTPException(status_code=404, detail=f"Skill not found: {req.id}")
        grant = await grant_store.issue_grant(
            agent_id, req.id,
            is_restriction=not req.enabled, reason=reason, issued_by="captain",
        )
        grant_id = grant.id
```
REPLACE:
```python
        from probos.tools.protocol import ToolPermission, permission_includes
        tool_rows = perms.get_active_grants_sync(agent_id, req.id)
        # BF-1061: each switch writes one new row that carries the reason (the
        # store row is the durable record; the event is not persisted). Off is
        # a restriction at NONE (one at READ left a READ-for-all tool usable);
        # On is a standing grant at READ. Written first, so a failed revoke on
        # Off leaves the tool off.
        grant = await perms.issue_grant(
            agent_id, req.id,
            ToolPermission.READ if req.enabled else ToolPermission.NONE,
            is_restriction=not req.enabled, reason=reason, issued_by="captain",
        )
        if req.enabled:
            # On supersedes every restriction and every grant that does not
            # exceed READ; a grant above READ (a Tool Certifications WRITE
            # grant) is kept, so On never lowers access.
            tool_superseded = [
                g for g in tool_rows
                if g.is_restriction
                or not permission_includes(g.permission, ToolPermission.WRITE)
            ]
        else:
            # Off supersedes every earlier grant or restriction, so the readers
            # of grant rows agree with resolve_permission.
            tool_superseded = tool_rows
        revoked_ids = await _revoke_superseded(perms, tool_superseded)
        grant_id = grant.id
    elif req.kind == "skill":
        grant_store = getattr(runtime, "skill_grant_store", None)
        if grant_store is None:
            raise HTTPException(status_code=503, detail="skill_grant_store_unavailable")
        catalog = getattr(runtime, "cognitive_skill_catalog", None)
        if catalog is not None and catalog.get_entry(req.id) is None:
            raise HTTPException(status_code=404, detail=f"Skill not found: {req.id}")
        skill_rows = grant_store.get_active_grants_sync(agent_id, req.id)
        # BF-1061: a restriction wins over a grant in
        # effective_entries_for_agent, and this route is the only writer of
        # skill rows, so each switch writes one new row that carries the reason
        # and then revokes every earlier row: one live decision per skill.
        grant = await grant_store.issue_grant(
            agent_id, req.id,
            is_restriction=not req.enabled, reason=reason, issued_by="captain",
        )
        revoked_ids = await _revoke_superseded(grant_store, skill_rows)
        grant_id = grant.id
```

**P-AGT-4** (`:1857-1859`, the capability branch: same calls, ids recorded)

SEARCH:
```python
        for g in store.get_active_grants_sync(agent_id, req.id):
            await store.revoke_grant(g.id)
        grant = await store.issue_grant(
```
REPLACE:
```python
        revoked_ids = await _revoke_superseded(
            store, store.get_active_grants_sync(agent_id, req.id),
        )
        grant = await store.issue_grant(
```

**P-AGT-5** (`:1872-1875`, the event payload)

SEARCH:
```python
                "resolution": "captain_granted" if req.enabled else "captain_restricted",
                "reason": req.reason,
                "source": "captain_set",
            },
```
REPLACE:
```python
                "resolution": "captain_granted" if req.enabled else "captain_restricted",
                "reason": req.reason,
                "source": "captain_set",
                # BF-1061: the row that carries the decision and the rows it superseded.
                "grant_id": grant_id,
                "revoked_grant_ids": revoked_ids,
            },
```

### Section 2: `docs/development/capability-affordance-layer.md`

**P-DOC-1** (`:171-173`; the SEARCH holds main's em dash)

SEARCH:
```markdown
  role/dept default vs explicit grant vs restriction). `POST
  /api/agent/{id}/capabilities/set` `{kind: tool|skill, id, enabled, reason}`
  (audit-logged) — the generalization of the AD-982 vision `set` endpoint.
```
REPLACE:
```markdown
  role/dept default vs explicit grant vs restriction). `POST
  /api/agent/{id}/capabilities/set` `{kind: tool|skill, id, enabled, reason}`
  (audit-logged) — the generalization of the AD-982 vision `set` endpoint.
  BF-1061: each switch writes one new row that carries the Captain's reason and
  soft-revokes the rows it supersedes; the store rows are the durable record
  (the event is not persisted). Off is a restriction (a tool at `none`) and
  supersedes every earlier row for the agent and item. On is a standing grant
  (a tool at `read`) and supersedes every restriction and every grant not above
  it; a tool grant above `read` is kept. For a skill the switch sets the
  per-agent effective set (`effective_entries_for_agent`), which the runtime
  skill loaders do not read yet (tracked separately).
```

### Section 3: `tests/test_bf1061_capability_switch_effect.py` (new file, full) (P-NEW-1)

```python
"""BF-1061 (#2146): the Captain's capability switch stores the decision it shows.

Contract: prompts/bf-1061-capability-switch-tool-off-skill-on.md (D1-D7).
T1-T18 and T21 drive ``POST /api/agent/{id}/capabilities/set`` through
``create_app`` over the real ``ToolRegistry``, ``ToolPermissionStore``,
``CognitiveSkillCatalog`` and ``SkillGrantStore`` and assert the effective
outcome (``resolve_permission``, ``effective_entries_for_agent``) before the
stored rows. The stores are DB-less there, as in
``test_ad983b_capability_enablement``. T19, T20 and T23 call the route
function over on-disk stores and reopen them; T22 drives the helper on disk.
"""

from __future__ import annotations

import asyncio
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from probos.api_models import SetCapability
from probos.cognitive.skill_catalog import CognitiveSkillCatalog
from probos.cognitive.skill_grants import SkillGrantStore
from probos.config import AuthConfig
from probos.events import EventType
from probos.routers.agents import set_agent_capability
from probos.tools.permissions import ToolPermissionStore
from probos.tools.protocol import ToolPermission, ToolResult, ToolType
from probos.tools.registry import ToolRegistry

_AGENT = "sci-1"
_URL = f"/api/agent/{_AGENT}/capabilities/set"
_RESPONSE_KEYS = {"agent_id", "kind", "id", "enabled", "grant_id"}

_SCIENCE_SKILL = """\
---
name: science-skill
description: A science department skill.
metadata:
  probos-department: science
  probos-min-rank: ensign
  probos-intents: "do_science"
---
# Science Skill
Body.
"""

_ENG_SKILL = """\
---
name: eng-skill
description: An engineering department skill.
metadata:
  probos-department: engineering
  probos-min-rank: ensign
  probos-intents: "do_engineering"
---
# Eng Skill
Body.
"""


class _StubTool:
    """A minimal ``Tool``: the route and the registry read only its metadata."""

    def __init__(self, tool_id: str) -> None:
        self._tool_id = tool_id

    @property
    def tool_id(self) -> str:
        return self._tool_id

    @property
    def name(self) -> str:
        return self._tool_id

    @property
    def tool_type(self) -> ToolType:
        return ToolType.INFRA_SERVICE

    @property
    def description(self) -> str:
        return "BF-1061 probe tool"

    @property
    def input_schema(self) -> dict[str, Any]:
        return {"type": "object"}

    @property
    def output_schema(self) -> dict[str, Any]:
        return {"type": "string"}

    async def invoke(
        self, params: dict[str, Any], context: dict[str, Any] | None = None,
    ) -> ToolResult:
        return ToolResult(output="unused")


def _tool_registry(store: ToolPermissionStore) -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(_StubTool("open_tool"))  # no matrix: READ for every rank
    registry.register(_StubTool("write_tool"), default_permissions={"ensign": "write"})
    registry.register(_StubTool("locked_tool"), default_permissions={"ensign": "none"})
    registry.set_permission_store(store)
    return registry


def _write_skills(root: Path) -> None:
    sci = root / "science-skill"
    sci.mkdir(parents=True)
    (sci / "SKILL.md").write_text(_SCIENCE_SKILL, encoding="utf-8")
    eng = root / "eng-skill"
    eng.mkdir(parents=True)
    (eng / "SKILL.md").write_text(_ENG_SKILL, encoding="utf-8")


def _rig(tmp_path: Path) -> Any:
    """A runtime holding the real registry, stores and catalog (DB-less stores)."""
    skills_dir = tmp_path / "skills"
    _write_skills(skills_dir)

    async def _setup() -> tuple[CognitiveSkillCatalog, SkillGrantStore, ToolPermissionStore]:
        catalog = CognitiveSkillCatalog(skills_dir=skills_dir, db_path=None)
        await catalog.start()
        skill_store = SkillGrantStore(db_path="")
        await skill_store.start()
        catalog.set_grant_store(skill_store)
        tool_store = ToolPermissionStore(db_path="")
        await tool_store.start()
        return catalog, skill_store, tool_store

    catalog, skill_store, tool_store = asyncio.run(_setup())
    agent = SimpleNamespace(id=_AGENT, agent_type="scientist", pool="science")
    runtime = MagicMock()
    runtime.registry = MagicMock()
    runtime.registry.get = MagicMock(return_value=agent)
    runtime.tool_permission_store = tool_store
    runtime.tool_registry = _tool_registry(tool_store)
    runtime.cognitive_skill_catalog = catalog
    runtime.skill_grant_store = skill_store
    runtime.ontology = None
    runtime.trust_network = None
    runtime.emit_event = MagicMock()
    cfg = MagicMock()
    cfg.auth = AuthConfig()
    runtime.config = cfg
    return runtime


def _route_runtime(**services: Any) -> Any:
    """Only the attributes ``set_agent_capability`` reads, without a MagicMock (T19, T20, T23)."""
    agent = SimpleNamespace(id=_AGENT, agent_type="scientist")
    return SimpleNamespace(
        registry=SimpleNamespace(get=lambda agent_id: agent if agent_id == _AGENT else None),
        emit_event=lambda *args, **kwargs: None,
        **services,
    )


def _client(runtime: Any, *, raise_server_exceptions: bool = True) -> TestClient:
    from probos.api import create_app

    return TestClient(create_app(runtime), raise_server_exceptions=raise_server_exceptions)


def _set(client: TestClient, kind: str, item: str, enabled: bool) -> dict[str, Any]:
    resp = client.post(_URL, json={"kind": kind, "id": item, "enabled": enabled})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert set(body) == _RESPONSE_KEYS
    assert type(body["grant_id"]) is str
    assert body["enabled"] is enabled
    return body


def _seed_tool(
    runtime: Any,
    tool_id: str,
    permission: ToolPermission,
    *,
    restriction: bool,
    reason: str = "seeded",
    expires_at: float | None = None,
) -> Any:
    return asyncio.run(runtime.tool_permission_store.issue_grant(
        _AGENT, tool_id, permission,
        is_restriction=restriction, reason=reason, issued_by="captain",
        expires_at=expires_at,
    ))


def _seed_skill(runtime: Any, skill: str, *, restriction: bool) -> Any:
    return asyncio.run(runtime.skill_grant_store.issue_grant(
        _AGENT, skill, is_restriction=restriction, reason="seeded", issued_by="captain",
    ))


def _tool(runtime: Any, tool_id: str) -> ToolPermission:
    return runtime.tool_registry.resolve_permission(_AGENT, tool_id)


def _tool_rows(runtime: Any, tool_id: str) -> list[Any]:
    return runtime.tool_permission_store.get_active_grants_sync(_AGENT, tool_id)


def _skills(runtime: Any) -> set[str]:
    return {
        e.name for e in runtime.cognitive_skill_catalog.effective_entries_for_agent(
            _AGENT, department="science", min_rank="ensign",
        )
    }


def _skill_rows(runtime: Any, skill: str) -> list[Any]:
    return runtime.skill_grant_store.get_active_grants_sync(_AGENT, skill)


# ===================== tool Off (D1) =======================================

def test_tool_off_removes_read_for_all_access(tmp_path: Path) -> None:
    """T1."""
    rt = _rig(tmp_path)
    client = _client(rt)
    assert _tool(rt, "open_tool") == ToolPermission.READ
    body = _set(client, "tool", "open_tool", False)
    assert _tool(rt, "open_tool") == ToolPermission.NONE
    rows = _tool_rows(rt, "open_tool")
    assert [(r.id, r.is_restriction, r.permission) for r in rows] == [
        (body["grant_id"], True, ToolPermission.NONE),
    ]


def test_tool_off_removes_matrix_write_access(tmp_path: Path) -> None:
    """T2."""
    rt = _rig(tmp_path)
    client = _client(rt)
    assert _tool(rt, "write_tool") == ToolPermission.WRITE
    _set(client, "tool", "write_tool", False)
    assert _tool(rt, "write_tool") == ToolPermission.NONE


def test_tool_off_revokes_every_earlier_row(tmp_path: Path) -> None:
    """T3: commission and certification grants and an old cap are all superseded."""
    rt = _rig(tmp_path)
    client = _client(rt)
    _seed_tool(rt, "open_tool", ToolPermission.READ, restriction=False, reason="commission")
    _seed_tool(rt, "open_tool", ToolPermission.WRITE, restriction=False, reason="certified")
    _seed_tool(rt, "open_tool", ToolPermission.READ, restriction=True, reason="old off")
    assert _tool(rt, "open_tool") == ToolPermission.READ
    body = _set(client, "tool", "open_tool", False)
    assert _tool(rt, "open_tool") == ToolPermission.NONE
    rows = _tool_rows(rt, "open_tool")
    assert [(r.id, r.is_restriction, r.permission) for r in rows] == [
        (body["grant_id"], True, ToolPermission.NONE),
    ]
    # The readers of raw grant rows (offered tools, triage precedent) see no grant.
    assert [
        g for g in rt.tool_permission_store.get_active_grants_sync(_AGENT)
        if not g.is_restriction
    ] == []


# ===================== tool On (D2) ========================================

def test_tool_off_then_on_restores_read(tmp_path: Path) -> None:
    """T4."""
    rt = _rig(tmp_path)
    client = _client(rt)
    _set(client, "tool", "open_tool", False)
    body = _set(client, "tool", "open_tool", True)
    assert _tool(rt, "open_tool") == ToolPermission.READ
    rows = _tool_rows(rt, "open_tool")
    assert [(r.id, r.is_restriction, r.permission) for r in rows] == [
        (body["grant_id"], False, ToolPermission.READ),
    ]


def test_tool_on_keeps_a_write_grant_and_lifts_a_cap(tmp_path: Path) -> None:
    """T5: On lifts the cap, keeps the WRITE grant and writes its own READ grant."""
    rt = _rig(tmp_path)
    client = _client(rt)
    certified = _seed_tool(rt, "open_tool", ToolPermission.WRITE, restriction=False)
    _seed_tool(rt, "open_tool", ToolPermission.READ, restriction=True, reason="cap")
    assert _tool(rt, "open_tool") == ToolPermission.READ
    body = _set(client, "tool", "open_tool", True)
    assert _tool(rt, "open_tool") == ToolPermission.WRITE
    assert body["grant_id"] != certified.id
    rows = _tool_rows(rt, "open_tool")
    assert [(r.id, r.is_restriction, r.permission) for r in rows] == [
        (certified.id, False, ToolPermission.WRITE),
        (body["grant_id"], False, ToolPermission.READ),
    ]


def test_tool_on_twice_leaves_one_read_grant_where_the_base_gives_none(tmp_path: Path) -> None:
    """T6: each On writes its own row and supersedes the earlier READ grant."""
    rt = _rig(tmp_path)
    client = _client(rt)
    assert _tool(rt, "locked_tool") == ToolPermission.NONE
    first = _set(client, "tool", "locked_tool", True)
    second = _set(client, "tool", "locked_tool", True)
    assert _tool(rt, "locked_tool") == ToolPermission.READ
    assert second["grant_id"] != first["grant_id"]
    rows = _tool_rows(rt, "locked_tool")
    assert [(r.id, r.is_restriction, r.permission) for r in rows] == [
        (second["grant_id"], False, ToolPermission.READ),
    ]


def test_tool_on_supersedes_an_observe_grant(tmp_path: Path) -> None:
    """T7: a grant below READ is superseded by the On's READ grant."""
    rt = _rig(tmp_path)
    client = _client(rt)
    _seed_tool(rt, "locked_tool", ToolPermission.OBSERVE, restriction=False)
    assert _tool(rt, "locked_tool") == ToolPermission.OBSERVE
    body = _set(client, "tool", "locked_tool", True)
    assert _tool(rt, "locked_tool") == ToolPermission.READ
    rows = _tool_rows(rt, "locked_tool")
    assert [(r.id, r.is_restriction, r.permission) for r in rows] == [
        (body["grant_id"], False, ToolPermission.READ),
    ]


def test_tool_on_supersedes_an_expiring_read_grant(tmp_path: Path) -> None:
    """T8: a timed READ grant is superseded by the On's standing READ grant."""
    rt = _rig(tmp_path)
    client = _client(rt)
    _seed_tool(
        rt, "locked_tool", ToolPermission.READ, restriction=False,
        expires_at=time.time() + 3600.0,
    )
    body = _set(client, "tool", "locked_tool", True)
    assert _tool(rt, "locked_tool") == ToolPermission.READ
    rows = _tool_rows(rt, "locked_tool")
    assert [(r.id, r.is_restriction, r.permission, r.expires_at) for r in rows] == [
        (body["grant_id"], False, ToolPermission.READ, None),
    ]


def test_tool_on_lifts_a_write_cap_and_keeps_a_full_grant(tmp_path: Path) -> None:
    """T21: a restriction above READ is lifted too; a grant above READ is kept."""
    rt = _rig(tmp_path)
    client = _client(rt)
    full = _seed_tool(rt, "open_tool", ToolPermission.FULL, restriction=False, reason="certified")
    _seed_tool(rt, "open_tool", ToolPermission.WRITE, restriction=True, reason="console cap")
    assert _tool(rt, "open_tool") == ToolPermission.WRITE
    body = _set(client, "tool", "open_tool", True)
    assert _tool(rt, "open_tool") == ToolPermission.FULL
    rows = _tool_rows(rt, "open_tool")
    assert [(r.id, r.is_restriction, r.permission) for r in rows] == [
        (full.id, False, ToolPermission.FULL),
        (body["grant_id"], False, ToolPermission.READ),
    ]


# ===================== skills (D2, D3, D7) =================================

def test_skill_off_then_on_returns_a_default_skill_to_the_effective_set(tmp_path: Path) -> None:
    """T9: the issue's second defect, a department-default skill."""
    rt = _rig(tmp_path)
    client = _client(rt)
    assert "science-skill" in _skills(rt)
    off = _set(client, "skill", "science-skill", False)
    assert "science-skill" not in _skills(rt)
    assert [(r.id, r.is_restriction) for r in _skill_rows(rt, "science-skill")] == [
        (off["grant_id"], True),
    ]
    on = _set(client, "skill", "science-skill", True)
    assert "science-skill" in _skills(rt)
    assert [(r.id, r.is_restriction) for r in _skill_rows(rt, "science-skill")] == [
        (on["grant_id"], False),
    ]


def test_skill_on_off_on_for_a_skill_outside_the_defaults(tmp_path: Path) -> None:
    """T10."""
    rt = _rig(tmp_path)
    client = _client(rt)
    assert "eng-skill" not in _skills(rt)
    _set(client, "skill", "eng-skill", True)
    assert "eng-skill" in _skills(rt)
    off = _set(client, "skill", "eng-skill", False)
    assert "eng-skill" not in _skills(rt)
    assert [(r.id, r.is_restriction) for r in _skill_rows(rt, "eng-skill")] == [
        (off["grant_id"], True),
    ]
    on = _set(client, "skill", "eng-skill", True)
    assert "eng-skill" in _skills(rt)
    assert [(r.id, r.is_restriction) for r in _skill_rows(rt, "eng-skill")] == [
        (on["grant_id"], False),
    ]


# ===================== rows already stored (D4) ============================

def test_stored_read_restriction_shows_off_at_read_then_on_holds_one_grant(
    tmp_path: Path,
) -> None:
    """T11 (C1): an old Off reads as before; the next On supersedes it."""
    rt = _rig(tmp_path)
    client = _client(rt)
    _seed_tool(
        rt, "open_tool", ToolPermission.READ, restriction=True,
        reason="Captain disabled capability",
    )
    assert _tool(rt, "open_tool") == ToolPermission.READ
    resp = client.get(f"/api/agent/{_AGENT}/capabilities")
    assert resp.status_code == 200, resp.text
    assert [
        (t["id"], t["granted"], t["source"], t["permission"]) for t in resp.json()["tools"]
    ] == [("open_tool", False, "restriction", "read")]
    body = _set(client, "tool", "open_tool", True)
    assert _tool(rt, "open_tool") == ToolPermission.READ
    rows = _tool_rows(rt, "open_tool")
    assert [(r.id, r.is_restriction, r.permission) for r in rows] == [
        (body["grant_id"], False, ToolPermission.READ),
    ]


def test_stored_read_restriction_then_off_removes_access(tmp_path: Path) -> None:
    """T12 (C1)."""
    rt = _rig(tmp_path)
    client = _client(rt)
    old = _seed_tool(rt, "open_tool", ToolPermission.READ, restriction=True)
    body = _set(client, "tool", "open_tool", False)
    assert _tool(rt, "open_tool") == ToolPermission.NONE
    rows = _tool_rows(rt, "open_tool")
    assert [(r.id, r.is_restriction, r.permission) for r in rows] == [
        (body["grant_id"], True, ToolPermission.NONE),
    ]
    assert old.id not in {r.id for r in rows}


def test_stored_stacked_tool_rows_collapse_on_the_next_off(tmp_path: Path) -> None:
    """T13 (C2): an old Off then On lists two rows; the next Off leaves one."""
    rt = _rig(tmp_path)
    client = _client(rt)
    _seed_tool(rt, "write_tool", ToolPermission.READ, restriction=True)
    _seed_tool(rt, "write_tool", ToolPermission.READ, restriction=False)
    assert _tool(rt, "write_tool") == ToolPermission.READ
    before = client.get(f"/api/agent/{_AGENT}/capabilities").json()["tools"]
    assert sorted(
        (t["granted"], t["permission"]) for t in before if t["id"] == "write_tool"
    ) == [(False, "read"), (True, "read")]
    _set(client, "tool", "write_tool", False)
    assert _tool(rt, "write_tool") == ToolPermission.NONE
    after = client.get(f"/api/agent/{_AGENT}/capabilities").json()["tools"]
    assert [
        (t["granted"], t["source"], t["permission"]) for t in after if t["id"] == "write_tool"
    ] == [(False, "restriction", "none")]


def test_stored_stacked_skill_rows_on_returns_the_skill_to_the_effective_set(
    tmp_path: Path,
) -> None:
    """T14 (C3): an old Off then On left the skill out; the next On writes one grant."""
    rt = _rig(tmp_path)
    client = _client(rt)
    _seed_skill(rt, "science-skill", restriction=True)
    old_grant = _seed_skill(rt, "science-skill", restriction=False)
    assert "science-skill" not in _skills(rt)
    before = client.get(f"/api/agent/{_AGENT}/capabilities").json()["skills"]
    assert [
        (s["granted"], s["source"]) for s in before if s["id"] == "science-skill"
    ] == [(False, "restriction")]
    body = _set(client, "skill", "science-skill", True)
    assert "science-skill" in _skills(rt)
    assert body["grant_id"] != old_grant.id
    assert [(r.id, r.is_restriction) for r in _skill_rows(rt, "science-skill")] == [
        (body["grant_id"], False),
    ]
    after = client.get(f"/api/agent/{_AGENT}/capabilities").json()["skills"]
    assert [
        (s["granted"], s["source"]) for s in after if s["id"] == "science-skill"
    ] == [(True, "grant")]


# ===================== the live event (D5) =================================

def test_live_event_names_the_decision_row_and_the_revoked_rows(tmp_path: Path) -> None:
    """T15: the payload of the live (not persisted) event."""
    rt = _rig(tmp_path)
    client = _client(rt)
    seeded = _seed_tool(rt, "open_tool", ToolPermission.READ, restriction=False)
    off = _set(client, "tool", "open_tool", False)
    on = _set(client, "tool", "open_tool", True)
    payloads = [
        c.args[1] for c in rt.emit_event.call_args_list
        if c.args and c.args[0] == EventType.CAPABILITY_ACCESS_RESOLVED
    ]
    assert [p["resolution"] for p in payloads] == ["captain_restricted", "captain_granted"]
    assert payloads[0]["grant_id"] == off["grant_id"]
    assert payloads[0]["revoked_grant_ids"] == [seeded.id]
    assert payloads[1]["grant_id"] == on["grant_id"]
    assert payloads[1]["revoked_grant_ids"] == [off["grant_id"]]


# ===================== write order (D3) ====================================

def test_tool_off_writes_the_restriction_before_revoking(tmp_path: Path) -> None:
    """T16: a failed revoke answers 500 and leaves the tool off."""
    rt = _rig(tmp_path)
    _seed_tool(rt, "open_tool", ToolPermission.READ, restriction=False)

    async def _failing_revoke(grant_id: str) -> bool:
        raise RuntimeError("BF-1061 probe: revoke failed")

    rt.tool_permission_store.revoke_grant = _failing_revoke
    client = _client(rt, raise_server_exceptions=False)
    resp = client.post(_URL, json={"kind": "tool", "id": "open_tool", "enabled": False})
    assert resp.status_code == 500
    assert _tool(rt, "open_tool") == ToolPermission.NONE


def test_skill_off_writes_the_restriction_before_revoking(tmp_path: Path) -> None:
    """T17: a failed revoke answers 500 and leaves the skill off."""
    rt = _rig(tmp_path)
    _seed_skill(rt, "eng-skill", restriction=False)
    assert "eng-skill" in _skills(rt)

    async def _failing_revoke(grant_id: str) -> bool:
        raise RuntimeError("BF-1061 probe: revoke failed")

    rt.skill_grant_store.revoke_grant = _failing_revoke
    client = _client(rt, raise_server_exceptions=False)
    resp = client.post(_URL, json={"kind": "skill", "id": "eng-skill", "enabled": False})
    assert resp.status_code == 500
    assert "eng-skill" not in _skills(rt)


# ===================== guard ===============================================

def test_unknown_tool_is_404_and_writes_nothing(tmp_path: Path) -> None:
    """T18."""
    rt = _rig(tmp_path)
    client = _client(rt)
    resp = client.post(_URL, json={"kind": "tool", "id": "ghost_tool", "enabled": False})
    assert resp.status_code == 404
    assert rt.tool_permission_store.get_active_grants_sync(_AGENT) == []


# ===================== on disk: the durable record (D5) ====================

async def test_tool_off_holds_after_a_restart(tmp_path: Path) -> None:
    """T19: the Off and the revocation are on disk, not only in the cache."""
    db = str(tmp_path / "tool_access.db")
    store = ToolPermissionStore(db_path=db)
    await store.start()
    await store.issue_grant(_AGENT, "open_tool", ToolPermission.READ, reason="commission")
    runtime = _route_runtime(tool_permission_store=store, tool_registry=_tool_registry(store))
    out = await set_agent_capability(
        _AGENT, SetCapability(kind="tool", id="open_tool", enabled=False), runtime,
    )
    await store.stop()

    reopened = ToolPermissionStore(db_path=db)
    await reopened.start()
    try:
        registry = _tool_registry(reopened)
        assert registry.resolve_permission(_AGENT, "open_tool") == ToolPermission.NONE
        rows = reopened.get_active_grants_sync(_AGENT, "open_tool")
        assert [(r.id, r.is_restriction, r.permission) for r in rows] == [
            (out["grant_id"], True, ToolPermission.NONE),
        ]
    finally:
        await reopened.stop()


async def test_tool_on_writes_a_reasoned_row_that_survives_a_restart(tmp_path: Path) -> None:
    """T20 (F1): the On's own row carries the Captain's reason; the stacked rows are revoked on disk."""
    db = str(tmp_path / "tool_access.db")
    store = ToolPermissionStore(db_path=db)
    await store.start()
    old_off = await store.issue_grant(
        _AGENT, "open_tool", ToolPermission.READ, is_restriction=True,
        reason="Captain disabled capability", issued_by="captain",
    )
    old_on = await store.issue_grant(
        _AGENT, "open_tool", ToolPermission.READ,
        reason="Captain enabled capability", issued_by="captain",
    )
    runtime = _route_runtime(tool_permission_store=store, tool_registry=_tool_registry(store))
    out = await set_agent_capability(
        _AGENT,
        SetCapability(kind="tool", id="open_tool", enabled=True, reason="BF-1061 restore"),
        runtime,
    )
    await store.stop()

    reopened = ToolPermissionStore(db_path=db)
    await reopened.start()
    try:
        assert _tool_registry(reopened).resolve_permission(_AGENT, "open_tool") == ToolPermission.READ
        rows = {g.id: g for g in await reopened.list_grants(active_only=False)}
        assert set(rows) == {old_off.id, old_on.id, out["grant_id"]}
        decision = rows[out["grant_id"]]
        assert (
            decision.is_restriction, decision.permission, decision.reason,
            decision.issued_by, decision.revoked,
        ) == (False, ToolPermission.READ, "BF-1061 restore", "captain", False)
        for old in (old_off, old_on):
            assert (rows[old.id].revoked, rows[old.id].reason) == (True, old.reason)
            assert rows[old.id].revoked_at is not None
    finally:
        await reopened.stop()


async def test_revoke_superseded_skips_a_row_already_revoked_on_disk(tmp_path: Path) -> None:
    """T22 (F4): with an on-disk store, a row revoked first is not reported; a live row is."""
    from probos.routers.agents import _revoke_superseded

    store = ToolPermissionStore(db_path=str(tmp_path / "tool_access.db"))
    await store.start()
    try:
        gone = await store.issue_grant(_AGENT, "open_tool", ToolPermission.READ, reason="first")
        live = await store.issue_grant(_AGENT, "open_tool", ToolPermission.READ, reason="second")
        assert await store.revoke_grant(gone.id) is True
        assert await _revoke_superseded(store, [gone, live]) == [live.id]
        assert store.get_active_grants_sync(_AGENT, "open_tool") == []
    finally:
        await store.stop()


async def test_skill_on_writes_a_reasoned_row_that_survives_a_restart(tmp_path: Path) -> None:
    """T23 (F1): the skill On's own row carries the reason; the stacked rows are revoked on disk."""
    db = str(tmp_path / "skill_grants.db")
    store = SkillGrantStore(db_path=db)
    await store.start()
    old_off = await store.issue_grant(
        _AGENT, "science-skill", is_restriction=True,
        reason="Captain disabled capability", issued_by="captain",
    )
    old_on = await store.issue_grant(
        _AGENT, "science-skill", reason="Captain enabled capability", issued_by="captain",
    )
    out = await set_agent_capability(
        _AGENT,
        SetCapability(kind="skill", id="science-skill", enabled=True, reason="BF-1061 restore"),
        _route_runtime(skill_grant_store=store),
    )
    await store.stop()

    reopened = SkillGrantStore(db_path=db)
    await reopened.start()
    try:
        active = reopened.get_active_grants_sync(_AGENT, "science-skill")
        assert [(g.id, g.is_restriction, g.reason) for g in active] == [
            (out["grant_id"], False, "BF-1061 restore"),
        ]
        rows = {g.id: g for g in await reopened.list_grants(active_only=False)}
        assert set(rows) == {old_off.id, old_on.id, out["grant_id"]}
        for old in (old_off, old_on):
            assert (rows[old.id].revoked, rows[old.id].reason) == (True, old.reason)
    finally:
        await reopened.stop()
```

Builder notes for Section 3:
- T16 and T17 replace `revoke_grant` on the store instance; the stores define no `__slots__` (`permissions.py:39-65`, `skill_grants.py:63-89`).
- T19, T20, T22 and T23 are `async def` under `asyncio_mode = "auto"` (`pyproject.toml:181`), as `test_ad1007_capability_gate.py` is; their on-disk stores are opened and closed on the test's own loop.
- T22 imports `_revoke_superseded` inside the function, so the file collects on main (red-first). Do not move the import to the top.
- If T11's or T13's GET shows more fields or another order, report it; do not loosen the comparison. The GET tool list is one entry per active row (`agents.py:1264-1277`).
- T5 and T21 compare rows in cache order: the seeded rows first, then the new grant (`permissions.py:110-160` appends). If the order differs, report it.

## 7. Mutation table (to execute; not run)

Anchors are on the post-change `agents.py`. Each mutant is applied alone; the campaign runs the new file and `tests/test_ad1007_capability_gate.py` (the files Revision 1 used). T-ids are in the new file.

| # | Mutant (anchor -> replacement) | Killed by |
|---|---|---|
| M1 | tool `ToolPermission.READ if req.enabled else ToolPermission.NONE,` -> `ToolPermission.READ,` | T1, T2, T12, T13, T16, T19 |
| M2 | tool Off `tool_superseded = tool_rows` -> `tool_superseded = []` | T3, T12, T13, T15, T16 (200, not 500), T19 |
| M3 | tool: move the `grant = await perms.issue_grant(` statement (its four lines) below the `revoked_ids = await _revoke_superseded(perms, tool_superseded)` line | T16 |
| M4 | tool On: delete the line `or not permission_includes(g.permission, ToolPermission.WRITE)` | T6, T7, T8, T20 |
| M5 | tool On: in that line `ToolPermission.WRITE` -> `ToolPermission.READ` | T6, T8, T20 |
| M6 | tool On: in that line `ToolPermission.WRITE` -> `ToolPermission.FULL` | T5 |
| M7 | tool On: `if g.is_restriction` / `or not permission_includes(...)` -> `if not permission_includes(...)` (restrictions no longer named) | T21 |
| M8 | tool On: the `tool_superseded = [ ... ]` list -> `tool_superseded = tool_rows` | T5, T21 |
| M9 | tool On: the `tool_superseded = [ ... ]` list -> `tool_superseded = []` | T4, T5, T6, T11, T20, T21 |
| M10 | tool `ToolPermission.READ if req.enabled` -> `ToolPermission.WRITE if req.enabled` | T4, T6, T11 |
| M11 | tool issue_grant `reason=reason,` -> `reason="captain_set",` | T20 |
| M12 | skill `is_restriction=not req.enabled,` -> `is_restriction=False,` | T9, T10, T17 |
| M13 | skill `_revoke_superseded(grant_store, skill_rows)` -> `_revoke_superseded(grant_store, [])` | T9, T10, T14, T17 (200, not 500), T23 |
| M14 | skill: move the `grant = await grant_store.issue_grant(` statement (its four lines) below the `revoked_ids = await _revoke_superseded(grant_store, skill_rows)` line | T17 |
| M15 | skill issue_grant `reason=reason,` -> `reason="captain_set",` | T23 |
| M16 | delete `"revoked_grant_ids": revoked_ids,` | T15 |
| M17 | delete `"grant_id": grant_id,` from the payload | T15 |
| M18 | capability branch: `store.get_active_grants_sync(agent_id, req.id)` -> `[]` | `test_ad1007_capability_gate.py::test_set_capability_revokes_opposite_first` |
| M19 | `"captain_granted" if req.enabled else "captain_restricted"` -> swapped | T15 |
| M20 | `_revoke_superseded`: `if await store.revoke_grant(row.id):` -> `if await store.revoke_grant(row.id) or True:` | T22 |

**Equivalent mutants:** none. (v2's E1, the skill `expires_at` condition, is gone with the reuse.)

**Survivors by design:**
- **SV2:** docstrings, comments and the doc paragraph.
- **SV3:** On's order (revoke before the new row). No state this contract pins differs without a failure injection on On (D3).
- (v2's SV1 is now M20, killed by T22.)

**Totals:** 20 mutants to kill (M1-M20); 0 equivalent; 2 survivors by design (SV2, SV3).

**Input matrix:**

| Dimension | Cells and tests |
|---|---|
| Tool base | READ-for-all: T1, T3, T4, T5, T11, T12, T15, T16, T19, T20, T21, T22; matrix WRITE: T2, T13; matrix NONE: T6, T7, T8 |
| Earlier rows | none: T1, T2, T4, T6, T9, T10; grants at or below READ: T3, T7, T8, T15, T16, T17, T19; grants above READ: T3, T5, T21; old cap at READ: T3, T5, T11, T12; cap above READ: T21; stacked: T13, T14, T20, T23 |
| Switch | Off: T1-T3, T12, T13, T16, T17, T19; On: T5, T7, T8, T11, T14, T20, T21, T23; sequences: T4, T6, T9, T10, T15 |
| Store | DB-less: T1-T18, T21; on disk with reopen: T19, T20, T23; on disk, helper: T22 |
| Reason in the new row | T20 (tool), T23 (skill) |
| Failure | revoke raises: T16, T17; already revoked: T22; unknown tool: T18 |

**Gaps (named, not covered):**
- **G1. The running vessel.** Nothing here reads `%LOCALAPPDATA%\ProbOS\data`; whether old READ restrictions exist there is unknown (follow-up 2).
- **G2. The HXI rendering.** No React test; the contract asserts the GET payload (T11, T13, T14), not what any panel draws.
- **G3. Writers after the switch.** A triage approval or a console grant written after a Personnel Off still lifts it through the registry's row order (`registry.py:331-339`). That is outside this route (follow-up 1).
- **G4. Concurrent switches** on the same item can interleave between the snapshot and the revocations (blind spot 6).
- **G5. The runtime skill loaders** do not read the effective set (D7); no test here claims they do.
- **G6. The DB-less helper case** (F4): `_revoke_superseded` reports an already-revoked id with a DB-less store; documented in its docstring, not tested (production stores are on disk, D5).

## 8. What This Does NOT Change

- `ToolRegistry.resolve_permission`, `effective_entries_for_agent`, the three stores and their schemas.
- `event_persistence.py` and the AD-1195 contract: the event stays grandfathered (live only).
- The runtime skill loaders (`use_skill_tool.py`, `cognitive_agent.py`, `skill_bridge.py`, `get_descriptions` callers): D7, separate issue.
- The Tool Certifications console routes (`crew.py:370-461`), `/tool-access`, the MCP and ARD access routes, commissioning and capability triage.
- The capability branch's behaviour (it records revoked ids only).
- The request model `SetCapability` and the response keys.
- `CapabilityPanel.tsx` and every UI file; no new route.
- The event type and its two `resolution` values.

## 9. Acceptance Criteria

1. P-AGT-1..5, P-DOC-1 and P-NEW-1 applied exactly; the oracle's byte comparison passes.
2. The focused command passes; the new file collects 23 tests.
3. Red-first against main's `src/` (the new file only): 22 red, 1 green (T18).
4. The mutation campaign kills M1-M20; SV2 and SV3 recorded as such.
5. A tool Off yields `resolve_permission == NONE` with exactly one active row for the item; a tool On yields at least READ, no active restriction, one new READ grant and every grant above READ that was active before; a skill Off or On leaves exactly one active row and the matching membership in `effective_entries_for_agent` (T1-T14, T21).
6. Every switch's new row carries the request's reason and survives a store reopen, and the superseded rows stay on disk revoked with their own reasons (T19, T20, T23).
7. The response keys and types are unchanged (asserted in every `_set`), and `grant_id` is always the row the request wrote.
8. The live event carries `grant_id` and `revoked_grant_ids` (T15); no claim says it is persisted.
9. ruff, pyflakes and the architecture check pass (run by the orchestrator).
10. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

## 10. Verified Against Codebase (2026-12-13, main `3534964c5de2188be6169def1827515e539cfce7`; additions 2026-12-14)

```
git rev-parse HEAD
  3534964c5de2188be6169def1827515e539cfce7

Grep "capabilities/set|def set_agent_capability" src/probos/routers/agents.py
  1801: @router.post("/{agent_id}/capabilities/set")
  1802: async def set_agent_capability(
Read agents.py:1797-1889
  1829-1831: grant = await perms.issue_grant(agent_id, req.id, ToolPermission.READ, is_restriction=not req.enabled, ...
  1841-1844: grant = await grant_store.issue_grant(agent_id, req.id, is_restriction=not req.enabled, ...
  1857-1858: for g in store.get_active_grants_sync(agent_id, req.id): await store.revoke_grant(g.id)
  1872: "resolution": "captain_granted" if req.enabled else "captain_restricted",
  1883-1889: return {"agent_id", "kind", "id", "enabled", "grant_id"}
Read agents.py:1221-1320
  1221: def _rank_dept_for_agent(runtime, agent) -> tuple[str | None, str | None]:   (Tier-2: (None, None))
  1264: for grant in perms.get_active_grants_sync(agent_id):   (tool list = one entry per row)
  1272-1274: "permission": grant.permission.value, "granted": not grant.is_restriction, "source": ...
  1294: effective = catalog.effective_entries_for_agent(
  1308-1320: restricted skills surfaced with granted False, source "restriction"
Read registry.py:276-360
  296-315: scope layers return NONE before the Captain layer
  324-326: no matrix -> base_perm = ToolPermission.READ
  331-339: restriction lowers only when lower; grant raises only when higher; rows in cache order
  343-360: check_permission -> resolve_permission -> permission_includes
Read permissions.py (whole)
  88-90: _load_cache SELECT ... WHERE revoked = 0 ...   (no ORDER BY)
  110-160: issue_grant inserts and appends to the cache
  162-176: revoke_grant: UPDATE ... SET revoked = 1, revoked_at = ? WHERE id = ? AND revoked = 0; False when rowcount == 0 (on disk only)
  178-201: get_active_grants_sync filters by agent and tool from the cache
  203-217: list_grants(*, active_only=True); active_only=False -> "SELECT * FROM tool_access_grants ORDER BY issued_at DESC"
Read skill_grants.py (whole)
  48-60: SkillAccessGrant(id, agent_id, skill_name, is_restriction, reason, issued_by, issued_at, expires_at, revoked, revoked_at)
  132-178: issue_grant only inserts
  180-193: revoke_grant soft-revokes; False when rowcount == 0 (on disk only)
  195-215: get_active_grants_sync(agent_id, skill_name)
  217: async def list_grants(self, *, active_only: bool = True)
Read skill_catalog.py:362-480
  395-396: granted / restricted sets from every active row
  404-406: "Remove explicitly restricted skills (a restriction wins over a default)."
  418: get_descriptions -> self.list_entries(department=department, min_rank=agent_rank)
  438: def find_by_intent(self, intent_name: str)   (no agent filter)
  476-480: def find_triggered_skills(self, intended_actions, intent_name, department=None, ...)
Grep "class ToolPermission|NONE|OBSERVE|READ|permission_includes" src/probos/tools/protocol.py
  36-40: NONE, OBSERVE, READ, WRITE, FULL
  44-50: _PERMISSION_ORDER NONE 0 .. FULL 4
  53-58: def permission_includes(held, required) -> bool
Read crew.py:370-461
  413-416: "is_restriction=True issues a restriction (the per-agent off-switch) ... (use ``none`` to fully disable a READ-for-all mesh tool"
  433-438: console grant or restriction at a body-chosen permission, issued_by="captain"
Read mcp_servers.py:1051-1056
  1054-1055: permission=ToolPermission.WRITE if body.enabled else ToolPermission.NONE, is_restriction=not body.enabled
Read ard.py:399-404
  402-403: ToolPermission.READ if body.enabled else ToolPermission.NONE, is_restriction=not body.enabled
Read finalize.py:955-957
  "The off-switch is a reversible, audit-retained Captain ``is_restriction`` grant (permission ``none``)"
Read commissioning.py:139-143
  existing = tool_permission_store.get_active_grants_sync(agent_id, reg.tool_id); if existing: continue
Read capability_triage.py:131-164, 863-879
  141: not g.is_restriction and g.permission != ToolPermission.NONE
  159: if g.tool_id != tool_id or g.is_restriction or g.agent_id == requester_id: continue
  872-878: approval issues a grant at the derived permission
Read agentic_dispatch.py:3160-3169, 3258-3275
  3166: if not g.is_restriction and g.tool_id not in _GATED_TOOL_IDS
  3267-3273: registry.register(UseSkillTool(runtime=runtime), provider="AD-1068", ...); skill_ids = ["use_skill"]
Read routers/tools.py:64-91
  79: if not getattr(g, "is_restriction", False): tool_held.setdefault(...)
Read commands_tool_access.py:144-151
  is_restriction=True ... "Restricted {callsign} to max {perm_str}"
Read chat.py:1394-1405
  expires_at = _time.time() + req.duration_hours * 3600.0 ... issue_grant(..., expires_at=expires_at)
Read CapabilityPanel.tsx:89-102, 220-271, 362-365
  98: reason: enabled ? 'Captain enabled capability' : 'Captain disabled capability',
  259: const next = !cap.granted;
  365: `${word} · ${cap.permission}`
Read api_models.py:472-486
  486: reason: str = Field(default="", max_length=280)
Read event_persistence.py:1-125, 184, 477-479
  47: DECLARATIONS: Mapping[str, Persistence] = MappingProxyType({   (no CAPABILITY_ACCESS_RESOLVED)
  118-119: # AD-1195 snapshot: may only shrink (promotion). / GRANDFATHERED: frozenset[str] = frozenset({
  184: "CAPABILITY_ACCESS_RESOLVED",   (inside GRANDFATHERED)
Read substrate/durable_events.py:399-442, 584-633
  410: row_id = await self._sink.log(ROUTED_CATEGORY, record.event, data=_row_data(record))
  589-601: _row_data: bounded projection, cut to DURABLE_PAYLOAD_MAX_BYTES (4096)
Read config_models/core.py:146-150
  148: retention_days: int = 7          # Delete events older than N days (0 = keep forever)
  149: max_rows: int = 100_000
Read runtime.py:742, 4200-4207
  742: self.durable_events = DurableEventRouter(self.event_log)
  4205-4207: await self.event_log.prune(retention_days=cfg.retention_days, max_rows=cfg.max_rows)
Read startup/communication.py:765-770, 875-880
  767-769: SkillGrantStore(db_path=str(data_dir / "skill_grants.db"))
  877-879: ToolPermissionStore(db_path=str(data_dir / "tool_permissions.db"))
Read tools/use_skill_tool.py:100-176
  114: visible = catalog.list_entries(department=department, min_rank=rank)
  126-133: not name / entry is None / (visible_names and name not in visible_names) -> discovery; an empty visible set serves any entry
  174: return catalog.list_entries()
Read skill_bridge.py:100-115
  108-110: entries = self._catalog.list_entries(department=department, min_rank=agent_rank)
Grep "\.get_descriptions\(|\.find_by_intent\(|\.find_triggered|\.get_instructions\(" src
  acm.py:537, cognitive_agent.py:6654/6666/6725/8391/8400/8666, proactive.py:2753, routers/skills.py:224,
  tools/use_skill_tool.py:149, skill_bridge.py:237, standing_orders.py:529
Read tests/test_ad983b_capability_enablement.py:1-309
  193-236: _api_runtime: DB-less stores, MagicMock runtime, create_app
  255-274: test_post_set_skill_grant_then_restrict asserts rows only
Read tests/test_ad1007_capability_gate.py:134-170
  158: async def test_set_capability_revokes_opposite_first
Read tests/test_ad423b_tool_permissions.py:36-100
  _StubTool shape; ToolType.INFRA_SERVICE
Read registry.py:111-207
  126: def set_permission_store(self, store); 158-197: register(tool, *, default_permissions=...)
Read protocol.py:243-300
  279-300: ToolRegistration.to_dict reads tool.name, tool_type, description, input_schema, output_schema
Grep "^# ProbOS Progress|^## Era V" PROGRESS.md DECISIONS.md
  PROGRESS.md:1: # ProbOS Progress
  DECISIONS.md:11: ## Era V — Civilization (Phases 31-36)
git diff --stat 3534964c 3e6b69d4 -- src docs/development/capability-affordance-layer.md tests/test_ad1195_event_persistence_contract.py
  (no output)
```

## 11. Absence Verified (2026-12-13; A8-A10 2026-12-14)

```
A1 CLAIM: no subscriber reads the payload keys of CAPABILITY_ACCESS_RESOLVED
   RUN:   Grep "CAPABILITY_ACCESS_RESOLVED|capability_access_resolved|captain_restricted|captain_granted" (repo, prompts excluded)
   FOUND: events.py:129 (definition), event_persistence.py:184 (GRANDFATHERED list: NOT persisted; v2 said "persisted whole", wrong),
          agents.py:1185 (vision route, other value), agents.py:1811/1867/1872/1879 (this route),
          tests/test_ad1195_event_persistence_contract.py:102 (golden snapshot list), tests/test_ad1213_delegated_approvals.py:2195 (a test name),
          PROGRESS.md/DECISIONS.md/roadmap.md (history)
   HOLDS: yes, no consumer of the keys; the UI has no hit; the round-1 reviewer's listener enumeration agrees (P5)

A2 CLAIM: no test posts "kind": "tool" to the route
   RUN:   Grep "capabilities/set" tests -> test_ad983b_capability_enablement.py, test_ad1007_capability_gate.py
          Grep "\"kind\": \"tool\"|kind=\"tool\"" tests -> test_ad1287_s2b_drift_recorder.py:294 (a drift record, unrelated)
   HOLDS: yes

A3 CLAIM: the route is the only writer of skill grants
   RUN:   Grep "\.issue_grant\(|\.revoke_grant\(" src -> 19 hits; skill store: only agents.py:1841
          Grep "skill_grant_store\b.*\.(issue_grant|revoke_grant)|grant_store\.issue_grant|grants\.issue_grant" src -> agents.py:1841
   HOLDS: yes; so a skill On may revoke every earlier skill row without losing another writer's grant

A4 CLAIM: every writer of a tool restriction for a non-composite tool id is a Captain surface
   RUN:   the same "\.issue_grant\(" enumeration
   FOUND: tool store writers: agents.py:1829 (this route), crew.py:434 (console, issued_by captain), commands_tool_access.py:103/144
          (Captain shell), chat.py:1399 (grant, timed), commissioning.py:144 (grant), capability_triage.py:872 (grant),
          ard.py:399 ("ard:" ids), mcp_servers.py:1051 ("mcp:" ids); other stores: commands_clearance.py, mcp_departments.py,
          agents.py:1859 (intent store)
   HOLDS: yes

A5 CLAIM: every reader of tool rows either goes through resolve_permission or reads raw grant rows as tabled in D1
   RUN:   Grep "is_restriction" src (91 lines) and Grep "effective_entries_for_agent|resolve_permission\(|check_permission\(" src
   FOUND: raw readers agentic_dispatch.py:3166, capability_triage.py:141/159, routers/tools.py:79/86, crew.py:139/393,
          agents.py:1273/1291, federation/ard/access.py:53/58 and mcp_bridge/access.py:53/58 (composite ids),
          crew_verifier.py:729/779/1101 (in-memory session projection, not store rows), intent_grants.py (intent store);
          resolver callers registry.py:354/419, context.py:76/89/100, commands_tool_access.py:272,
          self_telemetry_domains.py:192 and the check_permission callers in agentic_dispatch.py, acm.py:562, runtime.py:4560,
          skill_tool_resolver.py:73/87
   HOLDS: yes; the round-1 reviewer found four more (agent_work.py, swe_harness/result_offload.py, mcp_workbench.py,
          crew_verifier.py's live-source read) and ran them: they agree with NONE restrictions

A6 CLAIM: no store method is added or changed
   RUN:   the route uses get_active_grants_sync, issue_grant, revoke_grant (permissions.py:110/162/178, skill_grants.py:132/180/195,
          intent_grants.py:201/216); the tests also use the public list_grants (permissions.py:203, skill_grants.py:217)
   HOLDS: yes

A7 CLAIM: the focused command lists every test file that names the route, the two stores or the two resolvers
   RUN:   Grep "ToolPermissionStore|SkillGrantStore|effective_entries_for_agent|resolve_permission" tests -> 78 files
          (4 under tests/fixtures, 1 under tests/ablation); Grep "/capabilities|get_agent_capabilities|set_agent_capability|
          _rank_dept_for_agent" tests -> 6 files
   HOLDS: yes; the 73 test files plus test_ad1006, test_ad1000a, test_ad648, test_capability, test_ad1195 and the new file

A8 CLAIM: this route is the only producer of CAPABILITY_ACCESS_RESOLVED
   RUN:   Grep "CAPABILITY_ACCESS_RESOLVED|capability_access_resolved" src
   FOUND: agents.py:1811 (docstring), agents.py:1867 (the one emit_event), agents.py:1879 (log text),
          event_persistence.py:184 (GRANDFATHERED), events.py:129 (definition)
   HOLDS: yes

A9 CLAIM: no runtime skill loader reads the per-agent skill rows; only onboarding and Personnel's GET do
   RUN:   Grep "list_entries\(|effective_entries_for_agent\(" src
   FOUND: effective_entries_for_agent( at agent_onboarding.py:235, routers/agents.py:1294 (and its definition, skill_catalog.py:362);
          catalog list_entries( at use_skill_tool.py:114/174, skill_bridge.py:55/108, runtime.py:6785, routers/skills.py:194,
          routers/tools.py:118, sop/jit_bridge.py:203, commands_skill.py:120, skill_catalog.py:381/418 (the rest are RecordsStore.list_entries)
   HOLDS: yes (D7); the round-1 reviewer's executed route -> GET -> use_skill probe agrees

A10 CLAIM: no whole-log reader of events.db would see a routed CAPABILITY_ACCESS_RESOLVED row (bearing on follow-up 5 only)
   RUN:   Grep "durable_answer\(|ROUTED_CATEGORY" src
   FOUND: proactive.py:2328 and cognitive/infodynamic.py:114 query with exclude_category=ROUTED_CATEGORY; durable_answer is
          defined in substrate/durable_events.py:481 and called by tests
   HOLDS: yes
```

**Not verified:** no Python ran under the bridge for this draft (by reading). No live data was read. The authentication on `/api/agent/*` was not traced; this BF does not change it.

## 12. Check again at build time

- `agents.py:1797-1889` still matches the five SEARCH blocks (the HXI lane's AD-1312 slices change no route, per #2146).
- No new writer of `skill_access_grants` (A3) and no new raw reader of tool rows beyond A5: rerun both greps.
- `event_persistence.py:184` still lists `CAPABILITY_ACCESS_RESOLVED` in `GRANDFATHERED` (A8). If another change promotes it first, D5's "not persisted" becomes "also persisted for the retention window"; the design and the tests hold either way.
- `agents.py:1272` still returns `permission` on tool rows of the capabilities GET, and `crew.py:392-393` still returns `permission` and `is_restriction` from `GET /api/crew/{agent_id}/tools` (C1, section 4 and the live check read them there).

## 13. Prior Art and Blind Spots

**Internal prior work:** AD-909/909a (the off-switch is a NONE restriction, `crew.py:413-416`, `finalize.py:955-957`), AD-1007 (one live decision per item, a new row per switch, `agents.py:1854-1863`, `intent_grants.py:270`), AD-1009 (commissioning preserves any active per-agent decision, `commissioning.py:132-143`), AD-1019 and AD-1048 (MCP and ARD switches restrict at NONE), AD-1195 (which events events.db can answer for; a promotion path exists, used by AD-1337 S2 for `SECRET_MASKED`, `test_ad1195_event_persistence_contract.py:451-467`). Adopted: the first four, as the rule this BF extends to tools and skills. AD-1195 promotion: considered, deferred (follow-up 5), because the event store's retention cannot replace a permanent decision row.

**External prior art:** skipped. This is ProbOS-specific grant plumbing over existing stores. `docs/research/reference-projects.md` was not consulted (a BF, not a design AD).

**Blind spots:**
1. **Row order in the registry.** `resolve_permission` applies rows in cache order (`registry.py:331-339`), and `_load_cache` has no `ORDER BY` (`permissions.py:88-90`). After a successful Off one row per item stays active, so order cannot matter for it; after a successful tool On the rows are grants only (no restriction), and grants only raise, so order cannot matter either. A failed revoke leaves earlier rows beside the new one; for a tool Off the NONE restriction wins in the running process, and after a reopen an earlier grant can win (D3, measured in round 2). A grant from another writer after a Personnel Off (an approved triage grant) still lifts it (G3, follow-up 1).
2. **Scope layers decide first.** A disabled tool, a department scope or `restricted_to` returns NONE before the Captain layer (`registry.py:296-315`). On cannot lift them, yet the response says `enabled: true`. This was so before the BF and is not changed.
3. **The Personnel tool list is rows only** (`agents.py:1264`): a tool with no row has no switch there. Unchanged; it is why On always leaves a grant row.
4. **Off then On does not restore a revoked WRITE grant.** On restores READ. The revoked row stays in the on-disk store with its reason and `revoked_at`, and Tool Certifications can grant WRITE again.
5. **Old READ restrictions stay at read until switched** (C1). The capabilities GET returns them with `permission: "read"`; Personnel's editor draws them Off, `restricted`, as it draws a NONE restriction; making one truly off from Personnel takes On, then Off.
6. **Concurrency.** Two switches on the same item can interleave between the snapshot and the revocations and leave two rows. The capability branch has the same window; the stores are single-process.
7. **The vision route** (`agents.py:1185`, AD-982) has its own grant/revoke semantics and is untouched.
8. **Skill switches have no runtime effect** (D7): before and after this BF, the runtime skill loaders read department and rank. Separate issue.
9. **Provenance moves on On.** An On revokes a commission READ grant or a timed READ chat grant and writes the Captain's standing READ grant: the access is the same or higher, and the old rows stay in the on-disk store, revoked, with their reasons.

## 14. Rollout

**Commits:**
- One commit holds P-AGT-1..5, P-DOC-1 and the new test file; the trackers go in the same commit or a second one.
- Put each entry at the top of its log: in PROGRESS.md directly under `# ProbOS Progress`; in DECISIONS.md directly under `## Era V — Civilization (Phases 31-36)`.
- Run `d:/ProbOS/.venv/Scripts/python.exe scripts/gen_ad_ledger.py` and `... --check`, and commit what the generator writes.
- Stage explicit paths only. No roadmap row.
- `#LOADER` below was replaced at build time by #2150 (BF-1062, the runtime-skill-loader issue of Revision 2, filed 2026-12-14 03:35Z); the Revision 2 record keeps the placeholder text where it names it.

PROGRESS.md entry:
```
**BF-1061 (2026-12-14), #2146 -- the Captain's capability switch now stores the decision it shows: a tool Off removes access, and a skill On after an Off puts the skill back in the crew member's effective skill set.**
- **Cause.** `POST /api/agent/{id}/capabilities/set` wrote a tool Off as a restriction at read, which never lowers a read-for-all tool and only lowers a write tool to read; and it wrote every switch as one more row, so an On after an Off for a skill left the earlier restriction in force (a restriction wins over a grant).
- **Change.** D1-D7 of `prompts/bf-1061-capability-switch-tool-off-skill-on.md`: each switch writes one new row carrying the Captain's reason and soft-revokes the rows it supersedes. Off is a restriction (a tool at none) and supersedes every earlier row for the agent and item; On is a standing grant (a tool at read) and supersedes every restriction and every grant not above it, keeping a tool grant above read. The store rows are the durable record; the capability-access event (live only, not persisted) also names the new row and the revoked rows. Request and response shapes are unchanged.
- **What the Captain can check.** After a switch, a fresh `GET /api/agent/{id}/capabilities` (what Personnel loads) returns a tool switched Off as one restriction at `none`, and the executor refuses the tool; it returns a skill switched On after an Off as granted, back in the effective set that Personnel and onboarding read. Personnel's editor row shows On or Off and granted or restricted, never the permission level, and until it reloads it flips only the switch: its rows and labels stay as last loaded (its success handler does not refetch; unchanged here). The runtime skill loaders (`use_skill`, triggered and intent skills) do not read that set yet (#2150), so a skill switch does not change what a crew member can load at runtime. A tool Off written before this change keeps read access, and the GET returns its restriction at `read`, until it is switched On and Off again.
- **Recorded, not done.** The runtime skill loaders (#2150); row order in the registry's permission check, for grants written by other surfaces after an Off and for a tool Off whose revoke failed, after a restart; the Personnel panel reloading its rows after a switch; a read-only report of old read-level Off rows on the vessel; promoting the event to durable.
- Tests `tests/test_bf1061_capability_switch_effect.py` (23; 23 collected). Contract `prompts/bf-1061-capability-switch-tool-off-skill-on.md`.
```

DECISIONS.md entry:
```
### BF-1061 -- every capability switch writes its own row (2026-12-14, #2146)

- **The rule.** D1-D7 of `prompts/bf-1061-capability-switch-tool-off-skill-on.md`: each switch writes one new row carrying the Captain's reason, then soft-revokes what it supersedes. Off: a restriction (a tool at none), superseding every earlier grant and restriction for the agent and item, so exactly one row stays active. On: a standing grant (a tool at read), superseding every restriction and every grant not above it; for a tool, grants above read stay (so On never lowers access and two certification grants stay two); for a skill exactly one row stays active. The new row is written before the revocations; if a revocation fails the route answers 500 and the rows not yet revoked stay active beside the new one. The store rows are the durable record; the event stays live-only (AD-1195 grandfathered) and adds the new row and the revoked rows. Rows stored before the change read as before until the next switch; no migration.
- **Why.** A restriction only lowers to its own level, so a read-level Off left read access; and a restriction wins over a grant for skills, so a stacked On did nothing. The MCP, ARD and AD-909 off-switches already restrict at none, and the AD-1007 capability branch already writes one row per switch; revoking the grants on Off also makes the readers of raw grant rows (offered tools, triage precedent, the locker) agree with the permission check. On writes its own row, rather than reusing a standing grant, because the store row is the only permanent record of the Captain's reason: events.db prunes after seven days.
- **Scope.** For skills the switch governs the per-agent effective set (Personnel, onboarding); the runtime skill loaders are #2150.
- **Rejected.** A separate disabled marker (schema change for every reader); a startup rewrite of old read-level Off rows (the only marker is UI reason text, and it would silently remove access in use); an On that grants only where the base lacks access (needs the executor's rank in the route, a tool would vanish from Personnel); reusing an existing grant on On (the decision's reason would be stored nowhere permanent); promoting the event to durable instead (deferred: retention-bound, not a permanent record).
```

**The PR:** title, for example, `BF-1061 (#2146): the capability switch stores what it shows: tool Off removes access, skill On after Off returns to the effective set`. Body: `Refs #2146` (the orchestrator decides the issue's state after merge; recommendation in Revision 2), "What the PR proves", the focused result, the red-first count, the mutation campaign record and the gate receipt.

**What the PR proves:**
- Through the real route over the real registry, stores and catalog, a tool Off yields no access for a read-for-all tool and a write tool, and supersedes commission and certification grants and an old cap (T1-T3).
- A tool On restores at least read, keeps grants above read, lifts caps at any level and leaves one new read grant; a skill switch leaves one row and the matching membership in `effective_entries_for_agent` (T4-T10, T21).
- Rows stored by the old behaviour read as before and are superseded by the next switch (T11-T14).
- Every switch's new row carries the request's reason and survives a store reopen, with the superseded rows revoked on disk and their own reasons kept (T19, T20, T23); the helper skips a row already revoked on disk (T22).
- The live event names the new row and the revoked rows (T15); a failed revoke on Off answers 500 and leaves the new restriction active: the tool reads none in the running process (T16) and the skill is out of the effective set (T17).

**What it does not prove:**
- Anything on the running vessel; the vessel's data was not read (G1).
- The HXI rendering (G2). The panel's provenance label and row list change only on a reload; its success handler does not refetch (follow-up 7).
- A tool's level after a failed Off and a store reopen (row order; follow-up 1), or the outcome of a failed On (D3).
- The outcome when another surface writes a grant after an Off (G3) or two switches interleave (G4).
- Any runtime skill effect: `use_skill`, triggered and intent skills do not read the effective set (G5, #2150).
- That the event is persisted: it is not (D5).

**Live check (after merge and restart, by the Captain or the orchestrator):** in Personnel, switch a read-for-all tool Off for one crew member. **Positive:** a fresh `GET /api/agent/{agent_id}/capabilities` returns one row for that tool with `granted: false` and `"permission": "none"`, and `GET /api/crew/{agent_id}/tools` lists one active row for it with `"is_restriction": true` and `"permission": "none"`. **Failure:** either GET returns the tool's restriction at `read`, or more than one active row for the tool. Personnel's editor row is not evidence either way: after a reload it shows Off, restricted, which an old read restriction shows too, and before a reload its rows and labels stay as last loaded. **Inconclusive, not a pass:** the tool is not in the list.

**What this contract must not claim about the vessel:** that any old read-level Off row exists or does not exist; any count of crew members affected; anything about `%LOCALAPPDATA%\ProbOS\data`; that a skill switch changes what a crew member loads at runtime.

## 15. Follow-ups (recorded, not filed unless marked)

1. Make the registry's Captain layer order-independent (latest `issued_at` wins, or a restriction wins as for skills), or have a triage approval supersede a Personnel restriction explicitly (`registry.py:331-339`, `capability_triage.py:872-878`, `permissions.py:88-90`). Regression case its repair needs (round 2, F6): a tool Off whose revoke fails, over an earlier timed WRITE grant, reads `none` in the process and `write` after a store reopen; after the repair it must read `none` in both.
2. A read-only report of active tool restrictions at `read` whose reason is `Captain disabled capability` on the vessel, so the Captain can re-switch them (C1).
3. The HXI lane rewords the AD-1312 S4 drafts after merge (noted on #1366 and #2146).
4. Serialize switches per agent and item if concurrent Captain sessions become real (blind spot 6).
5. Promote `CAPABILITY_ACCESS_RESOLVED` to DURABLE under AD-1195 if a durable, queryable trail of switches is wanted in events.db (it would add the revocation correlation by key for the retention window; cost: `event_persistence.py` plus the counts in `test_ad1195_event_persistence_contract.py`, `test_ad1195_durable_event_seam.py`, `test_ad1195_durable_producers.py` and `test_ad1195_eventlog_pair_freeze.py`).
6. **To file now (orchestrator):** the runtime skill loaders ignore the per-agent skill switches (D7). Ready-to-file text in Revision 2.
7. **For the HXI lane (round 2, F5):** `CapabilityPanel.tsx:258-271`'s `onToggle` flips only `granted` (`:262`) and does nothing on success, so after a switch the provenance label and the row list stay as last loaded (Off over two legacy rows still shows two rows; Tool Off shows `Off ... granted`; Skill On shows `On ... restricted`) until the next GET. Direction: refetch `GET /api/agent/{id}/capabilities` on success. Owner: the HXI lane (AD-1312).
8. **With the next change to `routers/agents.py` (round 2, F7, injected-only):** qualify `_revoke_superseded`'s docstring "keeps the revoked row for audit" with "on disk" (a DB-less store keeps none), and the P-AGT-3 comment "a failed revoke on Off leaves the tool off" with "in the running process" (it becomes true unconditionally once follow-up 1 lands). Not done here so the emit and this candidate's measurements stand; the stores' own `revoke_grant` docstrings say the same ("retained for audit", `permissions.py:163`, `skill_grants.py:181`).

## Revision (2026-12-14, build time, by the orchestrator: measured results; no design change)

Measured by the orchestrator on 2026-12-14 against main `3534964c5de2188be6169def1827515e539cfce7` (the draft's base), on scratch checkouts, one process at a time at below-normal priority.

1. **The oracle.** Section 6 applies to main as 6 edits and one new file (`tests/test_bf1061_capability_switch_effect.py`, 543 lines); every SEARCH block occurs exactly once. `src/probos/routers/agents.py` +93 -17; `docs/development/capability-affordance-layer.md` +4.
2. **Lint and architecture (Acceptance 8).** `uvx ruff check --no-cache --output-format concise` on `src/probos/routers/agents.py` reports 61 diagnostics at main and 61 at the head; the new test file reports 0. pyflakes reports 1 at main and 1 at the head (`'pathlib.Path as _Path' imported but unused`, pre-existing; the change makes no name unused) and 0 on the new test file. `check_architecture_principles.py --check` prints `srp-size=93, layer-import=0, db-connect=30, unowned-task=13`; the store registry check passes (29 declarations, 75 store modules).
3. **Red-first (Acceptance 3), run.** The new file against main's `src/` (a scratch checkout of main with the file copied in): 16 failed, 3 passed of 19, the counts the contract derived; the three that pass are T7, T8 and T18. T1 fails with `assert <ToolPermission.READ: 'read'> == <ToolPermission.NONE: 'none'>`: through the real route and the real registry, main's Off leaves the tool at read.
4. **The mutation campaign (Acceptance 4), run** on a scratch checkout holding the emit, with the new file and `tests/test_ad1007_capability_gate.py` for each mutant (control: 34 passed). M1-M18 are all killed, every named kill test failing. E1 changes nothing observable (0 failed), as the contract says.
5. **The focused command (section 5)**, `-n 0`, on a scratch checkout holding the emit: **4,285 passed, 2 skipped, 37 warnings in 739 s** (the command's 79 test files; the unchanged-code files are included because the request asks for every file that names the route, the stores or the resolvers).

**Unchanged:** D1-D6, every `src/` and docs block, the test file, the cells and counts (19 functions, 19 collected), the focused command, the mutation table and the acceptance criteria apart from the numbers above.

## Revision 2 (2026-12-14, by `claude-architect`, after review round 1: F1-F4; design change in D2)

**Revision 1's measurements are of v2.** Its oracle line counts, red-first (16/3), campaign (M1-M18, E1) and focused result do not carry over to v3; rerun all of them. Its static results are expected to hold (the helper and branch structure are unchanged in kind), but rerun them too.

**F1 (P1): the reason of an On that reused a grant was stored nowhere durable. Decision: B, every switch writes its own row; event promotion considered, deferred.**

| Option | What it stores permanently | Cost | Compatibility | Fit | Reversibility |
|---|---|---|---|---|---|
| A. Promote the event to DURABLE | Nothing permanent: events.db prunes at 7 days / 100,000 rows (`config_models/core.py:148-149`); the reason of a reused-grant On is gone after a week, where main kept it forever in a row | `event_persistence.py` + counts in four AD-1195 test files (`test_ad1195_event_persistence_contract.py:452-469`, `:519-528`; `test_ad1195_durable_event_seam.py:332-336`; `test_ad1195_durable_producers.py:35-76`, `:170`, `:181`; `test_ad1195_eventlog_pair_freeze.py:517`); payload is small (reason max 280, `api_models.py:486`) and bounded by the router (`durable_events.py:589-601`); one producer (A8); whole-log readers exclude routed rows (A10) | No reader breaks | AD-1195's own promotion path (AD-1337 S2 precedent) | One-way: DECL-3 lets the snapshot only shrink |
| **B. (chosen) On writes a new row; supersedes restrictions and grants not above it** | The reason in the store row, as on main, for every switch; superseded rows keep theirs with `revoked_at` | Route only; tests T5-T8 and T14 change expectation, T20 and T23 added | `grant_id` is again always the written row, as on main | The capability branch's rule (`agents.py:1854-1863`) | Soft revokes only |
| C. Both | B plus a keyed decision-to-revocation link for 7 days | A's cost on top of B | as B | as both | as A |
| D. Keep reuse; add a store column for the last decision's reason | The reason, by a schema change | Migration in two stores, every reader | Schema change | New concept | Migration |

B restores exactly what main stored and removes the stacking without growing the reuse into new store surface; the reviewer's repeated-On stacking concern does not arise, because On supersedes every grant at or below READ (T6). A's only gain over B is the keyed correlation for a week; that is follow-up 5, not this BF. The reviewer's requested test "route -> real sink -> reopen" is T20 (tool) and T23 (skill): the durable sink of a switch is the store, and both tests call the route over on-disk stores, reopen them and read every row. They are red on main (the stacked rows stay active) and on v2 (no row carries the reason).

**F2 (P2): skill switches do not govern the runtime skill loader. Decision: (ii) split.** D7 states the scope. #2146 as filed is met by this BF: its directions name `resolve_permission` and `effective_entries_for_agent` as the outcomes to assert, and both now follow the switch. **Recommendation for #2146 after merge:** close it, with a comment that points to the loader issue and quotes D7's scope line. The PROGRESS, DECISIONS, title and PR lines in section 14 say "effective set" for skills and state that the runtime loaders do not follow it; none says a skill "comes back" or is usable at runtime.

**Ready-to-file issue (the orchestrator allocates its BF number and runs the duplicate search before filing):**

> **Title:** The runtime skill loaders ignore the Captain's per-agent skill switches: `use_skill`, triggered and intent skills read department and rank only
>
> **Severity:** Medium. **Reach:** ordinary (one click in Personnel's capability panel). **Owner:** the main lane.
>
> **Found by** the round-1 Diff Reviewer of BF-1061 (#2146) on 2026-12-14, by an executed probe; confirmed by reading by the orchestrator and `claude-architect`. No live vessel was touched.
>
> **What is wrong.** Personnel's skill switch writes per-agent rows to `skill_access_grants`, and `CognitiveSkillCatalog.effective_entries_for_agent` (`src/probos/cognitive/skill_catalog.py:362-406`) layers them on the department and rank defaults. Only onboarding (`agent_onboarding.py:235`) and Personnel's GET (`routers/agents.py:1294`) call it. The loaders a crew member uses at runtime do not:
> - `UseSkillTool.invoke` (`tools/use_skill_tool.py:114`) builds its visible set with `catalog.list_entries(department=..., min_rank=...)`, and when that set is empty it serves any catalog entry (`:126-133`); discovery falls back to every entry (`:174`). Registered for agentic turns at `cognitive/agentic_dispatch.py:3267-3273`.
> - `find_triggered_skills` filters by department and rank only (`skill_catalog.py:476-480`); called at `cognitive/cognitive_agent.py:6654` and `:6725`.
> - `find_by_intent` has no agent filter (`skill_catalog.py:438`); called at `cognitive/cognitive_agent.py:8391` and `cognitive/skill_bridge.py:237`.
> - `get_descriptions` uses `list_entries` (`skill_catalog.py:418`); called at `acm.py:537`, `proactive.py:2753`, `cognitive/standing_orders.py:529`.
> - `SkillBridge` builds the skill profile from `list_entries` (`cognitive/skill_bridge.py:108`).
>
> **Evidence (executed by the reviewer, route -> Personnel GET -> `ToolExecutor.invoke("use_skill", ...)`, on-disk stores, BF-1061 candidate):** an engineering skill switched Off then On reads `granted: true` in Personnel, but `use_skill` answers `found: false` and offers only the science skill; a science skill switched Off is absent from the effective set, but `use_skill` still returns its instructions.
>
> **Why it matters.** The Captain's skill switch changes what Personnel shows and what onboarding uses, not what a crew member can load. Medium, not High: a skill is instructions; every action it describes still passes the tool permission gate, which BF-1061 makes follow the tool switch.
>
> **Directions (the main lane's to choose).** Pass the agent id into these loaders and select through `effective_entries_for_agent`, including the empty-effective-set case in `use_skill`; one route -> loader test per consumer (catalog membership alone is not the outcome). Likely an AD-sized change with its own design: the loaders take department and rank today, not an agent id.
>
> **Depends on:** BF-1061 (#2146), which makes the per-agent rows one live decision per skill.

**Why ship the skill half now (F2's last question):** yes. It fixes the stored decision (one row per skill, with its reason), Personnel's display and onboarding's input, and the loader fix will select through exactly this effective set, so it needs these rows first. Nothing in this BF depends on the loaders.

**F3 (P3): cardinality.** "One live Captain decision per agent and item" is withdrawn everywhere. The contract now says: Off and skill On leave exactly one active row; tool On leaves the new READ grant plus every grant above READ that was already active (section 2, D2, P-DOC-1, section 14).

**F4 (P3, injected-only): the helper's docstring is qualified** (P-AGT-1): on disk an already-revoked row is not reported (T22, which also kills M20, v2's SV1); a DB-less store reports it (G6, documented, not tested; production opens both stores on disk, `startup/communication.py:767-769`, `:877-879`).

**Claims sweep** (a search of this file for each word, then each hit read and qualified):

| Word | Hits before | What changed |
|---|---|---|
| audit | 14 | "audit event" -> "event (live only)" or "the durable record is the store" (sections 1, 2, 3 D3-D6, 4, P-AGT-2, P-DOC-1, T15's name, section 9, 13, 14); `_revoke_superseded`'s "keeps the revoked row for audit" kept (true: soft revoke); the docs' existing "(audit-logged)" on main left as it is, qualified by the new sentence "the event is not persisted" |
| persist | 5 | "persists the payload whole" withdrawn (D5, A1); "persisted Off" (T19) kept: the store row is on disk |
| enforce | 4 | title and classification: "stores the decision it shows" for both kinds, "enforce" for tools only (the executor gate, reviewer P1) |
| restore / comes back | 9 | for tools kept ("restores read": the executor); for skills -> "returns to the effective set" (title, T9 and T14 names, D4 C3, D6, section 14) |
| on the vessel | 3 | kept in G1, follow-up 2 and the must-not-claim list; none asserts vessel state |
| the Captain sees | 1 | PROGRESS line now says the runtime skill loaders do not follow the switch (#LOADER) |
| one live | 6 | replaced by the exact cardinality (F3) |

**Unchanged from v2:** D1, D3's Off half, D4 C1-C2, D6's severity and envelope finding, P-AGT-4, P-AGT-5, every SEARCH block (all six still apply once to main; their files did not move between `3534964c` and `3e6b69d4`), the focused command, T1-T4, T9-T13 and T15-T19 bodies (T9, T14 and T15 renamed; T19 now builds its runtime with `_route_runtime`).

**For the orchestrator to run:** the oracle (6 edits + 1 new file); red-first on main (expect 22 red, 1 green: T18) and, optionally, on v2's emit (expect 8 red: T5-T8, T14, T20, T21, T23); the campaign M1-M20 with the new file and `test_ad1007_capability_gate.py`; the focused command; `uvx ruff check` on `agents.py` and the new file; pyflakes; `check_architecture_principles.py --check`. The AD-1195 contract tests are not touched by v3 (they stay in the focused command).

## Revision 3 (2026-12-14, build time, by the orchestrator: measured results of v3; `#LOADER` is #2150)

Measured by the orchestrator on 2026-12-14 against main `3e6b69d4e1cc9e8a19b7a3a06c26b7d739540d8b` (the base of the first candidate's oracle was `3534964c`; the files of the six SEARCH blocks did not move), on scratch checkouts, one process at a time at below-normal priority. Revision 1's measurements were of the first candidate and are superseded by these.

1. **The oracle.** Section 6 applies to main as 6 edits and one new file (`tests/test_bf1061_capability_switch_effect.py`, 657 lines, 23 functions); every SEARCH block occurs exactly once. `src/probos/routers/agents.py` +65 -8; `docs/development/capability-affordance-layer.md` +8.
2. **Lint and architecture (Acceptance 9).** `uvx ruff check --no-cache --output-format concise` on `src/probos/routers/agents.py` reports 61 diagnostics at main and 61 at the head; the new test file reports 0. pyflakes reports 1 at main and 1 at the head (`'pathlib.Path as _Path' imported but unused`, pre-existing; the change makes no name unused) and 0 on the new test file. `check_architecture_principles.py --check` prints `srp-size=93, layer-import=0, db-connect=30, unowned-task=13`; the store registry check passes (29 declarations, 75 store modules).
3. **Red-first (Acceptance 3), run.** The new file against main's `src/` (a scratch checkout of main with the file copied in): **22 failed, 1 passed** of 23, the counts the contract derived; the one that passes is T18. Against the first candidate's `src/` (the optional regression check): **8 failed, 15 passed** (T5-T8, T14, T20, T21, T23), as the contract predicts.
4. **The mutation campaign (Acceptance 4), run** on a scratch checkout holding the emit, with the new file and `tests/test_ad1007_capability_gate.py` for each mutant (control: 38 passed). **M1-M20 are all killed**, every named kill test failing; SV2 and SV3 are recorded by design.
5. **The focused command (section 5)**, `-n 0`, on a scratch checkout holding the emit: **4,289 passed, 2 skipped, 38 warnings in 871.84 s** (the command's 79 test files; the first candidate's run was 4,285 with 19 new tests).

**Unchanged:** D1-D7, every `src/` and docs block, the test file, the cells and counts (23 functions, 23 collected), the focused command, the mutation table and the acceptance criteria apart from the numbers above.

## Revision 4 (2026-12-14, by `claude-architect`, after review round 2: F3, F5 repaired in text; F6, F7 qualified and scheduled; no code change)

`Design: holds: round 2 upheld the durable boundary, the effective outcomes, every raw-row reader and the reversion run; F3-F7 are text overstatements or injected-only paths (a DB-less store, a forced revoke failure plus a reopen) in code this BF does not touch (registry.py:331-339, permissions.py:88-90, CapabilityPanel.tsx:258-271).`

**Section 6 is byte for byte unchanged** (every SEARCH/REPLACE block and the test file), so the oracle emits the same three files and Revision 3's measurements stand. Edits are in sections 2, 3 (D1, D3, D5, D6), 4, 13, 14 and 15 only.

| Finding | Decision | Where |
|---|---|---|
| F3 | The DECISIONS heading drops "and supersedes the rest"; the body states the cardinality (one row after Off and skill On; tool On keeps grants above read) and now the failure case | section 14, DECISIONS heading and "The rule" |
| F5 | Every Personnel claim after a switch now names the fresh GET; the panel's no-refetch success handler (`CapabilityPanel.tsx:258-271`, read 2026-12-14: `:262` flips `granted`, nothing on success) is stated and scheduled | section 2 (line 36), section 4 Personnel row, PROGRESS "The Captain sees" and "Recorded, not done", PR "does not prove", live check, follow-up 7 |
| F6 | Failed-Off claims carry their limits: a skill stays off whatever the row order (by reading, `skill_catalog.py:404-406`; T17 in process); a tool reads NONE in the running process (T16); after a reopen a tool's level depends on row order (reviewer measured `write`); no claim for a failed On | section 2 bullet 3, D3, blind spot 1, PR "proves" and "does not prove", DECISIONS "The rule", follow-up 1 regression case |
| F7 | Recorded; contract text says "on disk"; docstring left as is (follow-up 8) | section 2 bullet 4, D1 option B, D5, D6 (a), blind spots 4 and 9, follow-up 8 |

**Item 4 (the docstring): left as is.** It restates the stores' own `revoke_grant` docstrings ("retained for audit", `permissions.py:163`, `skill_grants.py:181`), it is true in production (both stores open on disk, `startup/communication.py:767-769`, `:877-879`), and editing it would void the oracle, red-first, campaign and focused runs (about 35 minutes) for an injected-only wording. Follow-up 8 queues the one-word edit, and the P-AGT-3 comment's "in the running process", for the next change to `routers/agents.py`.

**Also changed:** the PROGRESS "Change" line names "the capability-access event" instead of the member name, so no tracker line carries a closing-keyword substring.

**Commit-message sentences (word for word):**
- c0: no change unless it quotes the DECISIONS heading; then use "every capability switch writes its own row".
- c1 (replaces "a failed revoke leaves the item off"): "The new row is written before the revocations: if a revocation fails, the route answers 500 and a switched-off skill stays out of the effective set, and a switched-off tool reads none in the running process; after a restart the tool's level then depends on row order (recorded as a follow-up)."
- c2 (replaces the Personnel sentence of paragraph 1): "After a switch, a fresh load of Personnel (the capabilities GET) shows the stored decision: a tool switched Off as one restriction at none, a skill switched On as On in the effective set. The panel itself only flips the switch until it reloads; its rows and provenance label are refreshed on the next load (unchanged here, recorded for the HXI lane)."

**Sweep** (Grep over this file, case-insensitive where it matters; each hit read):

| Class | Pattern run | Hits handled |
|---|---|---|
| Personnel rendering | `Personnel[^\|]*(shows\|show \|reads\|lists\|sees\|display)\|(shows\|reads) (On\|Off)\|Captain sees\|its row reads` | 36, consumer row, PROGRESS, live check: qualified. C1, C3, blind spot 5 and Revision 2's issue text describe a GET-loaded state: kept |
| Cardinality | `supersedes the rest\|the rest\b\|every row\|exactly one\|all rows\|one row per` | DECISIONS heading; DECISIONS "The rule" and blind spot 1 now state the failure case. Acceptance 5 and D2 describe a successful switch (asserted by T1-T14, T21): kept |
| Failure without limit | `failed revoke\|leaves the item off\|500\|leaves? the (tool\|skill\|item) off\|stays off` | section 2, D3, PR proves: qualified. P-AGT-3 comment (`# Off leaves the tool off.`) and T16/T17 docstrings are in section 6: kept, true in process; comment queued in follow-up 8 |
| Audit retention | `audit\|keeps? the revoked\|reason kept\|stays? in the store\|retain\|row and its reason` | section 2, D1 B, D5, D6 (a), blind spots 4 and 9: "on disk". P-AGT-1 docstring: follow-up 8. P-DOC-1's "(audit-logged)" is main's text in a SEARCH block: kept. `crew.py`'s quoted "audit-retained" in section 10 is evidence: kept. Revision 2's table row is history: kept |
| Closing keywords in public text | `(?i)fix\|resolv\|close` over sections 14's PROGRESS/DECISIONS entries | the one hit (the event's member name in PROGRESS "Change") replaced |

**Not verified here:** the reviewer's measured `write` after a reopen (taken from the round-2 report; by reading, `_load_cache` has no `ORDER BY`, so the order is SQLite's); the commit messages' current wording (not in this worktree); that the docs paragraph (P-DOC-1) needs nothing (read: it states the rule for a successful switch, no failure, rendering or retention claim).

## Revision 5 (2026-12-14, by `claude-architect`, after review round 3: F5 completed in text, F8 repaired; no code change)

`Design: holds: round 3 upheld every code claim (P1, P4, P6, P7; F6 and F7 as recorded) over byte-identical src/ and tests/; F5 and F8 are prose about a component this BF does not touch (CapabilityRow, CapabilityPanel.tsx:130-164, draws On/Off and granted/restricted, never a permission level) and about a failed On, so the repair is to claim payload facts only and leave the failed On unpromised.`

**Section 6 is byte for byte unchanged** (every SEARCH/REPLACE block, the new test file and the docs paragraph P-DOC-1), so the oracle emits the same three files and Revision 3's measurements stand: 23 test functions, 23 collected, 20 mutants, the focused command unchanged. Revisions 1-4 are unchanged; this block supersedes Revision 4's c2 sentence (its `:1504`) and records, without rewriting them, that Revision 4's heading ("F5 repaired in text") and c0's "two P3 wording findings repaired" overstated: **F5 was partially repaired in Revision 4** and is completed here.

| Finding | Decision | Where |
|---|---|---|
| F5 (P3, ordinary) | Every permission level is now a fact of one of the two GETs: `GET /api/agent/{agent_id}/capabilities` (rows carry `granted`, `source`, `permission`; `agents.py:1272-1274`) and `GET /api/crew/{agent_id}/tools` (`permission`, `is_restriction`; `crew.py:392-393`). Personnel's editor (`personnel/ServiceRecord.tsx:467` mounts the edit mode; `CapabilityPanel.tsx:514-517`) is described only by what its row draws: On/Off, the name, the origin and `sourceLabel(source)` = `granted`/`restricted` (`:104-112`, `:150`, `:161`). The inspect view's tool provenance words come only from `toolProvenance` (`CapabilityPanel.tsx:363-365`), in the view the profile's Service tab mounts (`ProfileServiceTab.tsx:211`); the contract no longer cites it | D4 C1 and C3, section 4 Personnel row, G2, section 12, blind spot 5, PROGRESS bullet 3 (renamed "What the Captain can check"), live check |
| F8 (P3, injected-only) | D3's failed-On outcome sentence removed; no outcome is claimed for a failed On, matching section 2 bullet 3 and the PR "does not prove". The reviewer's probes (no earlier restriction: the skill is in the effective set; with one: out) are cited as the reason | D3 (line 78), last two sentences |

**Lines changed outside this block** (each one line replaced by one line; the file had 1,516 lines before this block and the block starts at 1,517):

| Line | Region | Old claim | New claim |
|---|---|---|---|
| 78 | D3 | a failed On leaves a tool restriction beside the grant and the skill off | no outcome claimed for a failed On; measured outcomes depend on earlier rows |
| 81 | D4 C1 | Personnel shows `restriction · read` (cited `:362-365`) | GET returns `permission: "read"`; editor draws Off, `restricted`, same as NONE |
| 83 | D4 C3 | Personnel shows Off, `restriction` | GET `source: "restriction"`; editor draws Off, `restricted` |
| 102 | Section 4 | Off rows read `Off · restriction · none`; On rows `On · granted · read` | the payload's rows; the editor draws no permission level |
| 1089 | G2 | panel reading by `CapabilityPanel.tsx:362-365` | the contract asserts the GET payload, not what any panel draws |
| 1318 | Section 12 | `:362-365` still renders `permission` | `agents.py:1272` and `crew.py:392-393` still return the fields |
| 1331 | Blind spot 5 | Personnel shows `restriction · read` | GET returns `permission: "read"`; editor draws Off, `restricted` |
| 1351 | PROGRESS bullet 3 | Personnel shows a restriction at none / at read | the GET returns them; the editor shows On or Off and granted or restricted |
| 1383 | Live check | the row reads Off with a restriction at `none`; failure: a restriction at `read` | positive and failure conditions on the two GETs only; the editor row is not evidence |

**Kept as written** (true): section 2 line 33 ("No claim is made for a failed On", now consistent with D3); 36, 43, 82, 1329 (row cardinality and the payload); 1090 (G3, the registry); 1352; 1373 and 1378 (failed Off qualified; failed On unpromised); follow-up 7 (the editor's stale `Off ... granted` / `On ... restricted` are words the row draws); DECISIONS entry (no rendering claim; its failure sentence, "the rows not yet revoked stay active beside the new one", holds for On and Off). Section 6's failed-Off text (P-AGT-3 comment at 268-269, T16/T17 docstrings at 876 and 891) is true in the running process, carries no failed-On or rendering claim, and stays under follow-up 8.

**What the contract proves after this revision:** the same as Revision 4 (section 14, "What the PR proves"), unchanged. **What it does not prove:** any HXI rendering, including what Personnel's editor or the inspect view draws (G2: no React test); the outcome of a failed On; a tool's level after a failed Off and a reopen.

**Sweep** (Grep tool over the prompt, the section 14 entries, the three message files `msg-b19v3-c{0,1,2}.lf.txt`, the PR template `pr-body-b19.tpl.lf.md` and P-DOC-1; counts are matching lines before this revision; each hit read):

| # | Pattern | Prompt | Sec. 14 | c0 | c1 | c2 | PR | Docs |
|---|---|---|---|---|---|---|---|---|
| 1 | `Personnel[^.;]{0,80}(show\|display\|draw\|render\|row\|reads\|see)` | 16 | 2 | 0 | 0 | 0 | 2 | 0 |
| 2 | `stays off` | 4 | 0 | 0 | 0 | 0 | 0 | 0 |
| 3 | `restriction at` | 9 | 2 | 1 | 1 | 1 | 3 | 0 |
| 4 | `restriction ·\|· (none\|read\|granted\|restricted)\|Off ·\|On ·` | 3 | 0 | 0 | 0 | 0 | 0 | 0 |
| 5 | ``at `?none\|at `?read`` | 15 | 5 | 1 | 1 | 1 | 5 | 2 |
| 6 | `failed (On\|revoke)\|leaves? the (item\|tool\|skill) off\|(shows\|reads\|draws) (On\|Off)\|Captain sees\|row reads\|shows? (a \|one )?(restriction\|standing\|On\|Off)` | 18 | 1 | 0 | 0 | 0 | 4 | 0 |
| 7 | `CapabilityPanel\.tsx:36\|ProfileServiceTab\|inspect` | 3 | 0 | 0 | 0 | 0 | 0 | 0 |
| 8 | `supersedes the rest` (cardinality, P1 class; the PR template was outside round 3's P1 search) | 2 (history) | 0 | 0 | 0 | 0 | 1 | 0 |

Dispositions: prompt rewritten at 78, 81, 83, 102, 1089, 1318, 1331, 1351, 1383; semantic hits (what the route writes, the Cause line, D1's table) kept; history (Revisions 2-4: 1435, 1444, 1450, 1465, 1493, 1494, 1503, 1504, 1510, 1512) kept. c0: no rendering or failed-On hit; its round-2 disposition overstates (sentence below). c1: its hits are the cause and the qualified failed-Off sentence of Revision 4; no change. c2: paragraph 1's Personnel sentences (patterns 3 and 5; "will see", "keeps showing"): replaced below. PR: line 9 and line 28 (rendering), line 7 and line 26 ("a failed revoke leaves the item off", unqualified for a tool after a restart and for a failed On), line 17 ("supersedes the rest"): replaced below. Docs: `a tool at none` / `at read` describe what is written; no claim of either class.

**Sentences word for word** (ASCII; checked by reading):

- **c0** (replaces "and again after round 2 of the amended candidate (two P3 wording findings repaired, two injected-only ones recorded as follow-ups)"): "again after round 2 of the amended candidate (two P3 wording findings, one of them only partly repaired there, and two injected-only ones recorded as follow-ups) and again after round 3 (the Personnel wording now states the two GETs' payloads and only the On or Off and granted or restricted that the editor row shows; no outcome is claimed for a failed On)"
- **c1:** no change.
- **c2** (replaces paragraph 1 from "and says what the Captain will see" through "until it is switched On and Off again."): "and says what the Captain can check after the next restart: a fresh capabilities GET (what Personnel loads) returns a tool switched Off as one restriction at none, with the executor refusing the tool, and a skill switched On after an Off as granted, in the effective set that Personnel and onboarding read. Personnel's editor row shows On or Off and granted or restricted, never the permission level, and until it reloads it flips only the switch: its rows and labels stay as last loaded (unchanged here, recorded for the HXI lane). The runtime skill loaders do not read that set yet (#2150), and a tool Off written before this change keeps read access, and the GET keeps returning its restriction at read, until it is switched On and Off again."
- **PR line 9** (the whole paragraph): "**What changes for the Captain, and what does not.** After the next restart, a fresh `GET /api/agent/{agent_id}/capabilities` (what Personnel loads) returns: for a tool switched Off, one restriction at `none`, and the executor refuses the tool; for a tool switched On, a standing read grant (a grant above read that was already active stays); for a skill switched Off and then On, a grant, and the skill is back in the effective skill set that Personnel and onboarding read. Personnel's editor row shows On or Off and granted or restricted, never the permission level, and until it reloads it flips only the switch (its rows and labels stay as last loaded; recorded for the HXI lane). The runtime skill loaders (`use_skill`, triggered, augmentation and intent skills) read department and rank only and do not follow a skill switch: that is #2150 (BF-1062), filed from this review, so a skill switch does not yet change what a crew member can load at runtime. A tool Off written before this change keeps read access, and the GET keeps returning its restriction at read, until it is switched On and Off again. Nothing is deployed before the restart."
- **PR line 28** (the whole paragraph): "**Live check (for the Captain, optional):** in Personnel, switch a read-for-all tool Off for one crew member. Positive: a fresh `GET /api/agent/{agent_id}/capabilities` returns one row for that tool with `granted: false` and `\"permission\": \"none\"`, and `GET /api/crew/{agent_id}/tools` lists one active row for it with `\"is_restriction\": true` and `\"permission\": \"none\"`. Failure: either GET returns the tool's restriction at `read`, or more than one active row for the tool. Personnel's editor row is not evidence either way: after a reload it shows Off, restricted, which an old read restriction shows too, and before a reload its rows and labels stay as last loaded. Inconclusive, not a pass: the tool is not in the list." (Write the JSON quotes as plain `"`; the backslashes here only escape them inside this quotation.)
- **PR line 7** (replaces "The new row is written before the revocations, so a failed revoke leaves the item off, and `grant_id` is that row, as before."): "The new row is written before the revocations: if a revocation fails, the route answers 500 and a switched-off skill stays out of the effective set, and a switched-off tool reads none in the running process (after a restart its level depends on row order, recorded as a follow-up); no outcome is claimed for a failed On. `grant_id` is that row, as before."
- **PR line 26:** replace "a failed revoke on Off answers 500 and leaves the item off (T16, T17)" with "a failed revoke on Off answers 500 and leaves the new restriction active: the tool reads none in the running process (T16) and the skill is out of the effective set (T17)", and replace "the HXI rendering;" with "the HXI rendering; a tool's level after a failed Off and a restart, or the outcome of a failed On;".
- **PR line 17:** replace "each switch writes its own row and supersedes the rest (D1-D3)" with "each switch writes its own row and soft-revokes what it supersedes (D1-D3)".

**Not verified here:** the round-3 reviewer's JSDOM render and failed-On probes (taken from its report; consistent with `CapabilityPanel.tsx:130-164` and `skill_catalog.py:395-406` by reading); the commit messages as committed on the head (read from the orchestrator's message files, not from `git log`); the oracle's re-emit of the trackers from this section 14 (the orchestrator runs it).

## Revision 6 (2026-12-14, by `claude-architect`, after review round 4: annotations deleted, none added; no code change)

`Design: suspect: the choice to load the Revision blocks with evidence annotations; every round-4 finding sat in one, and no code claim failed. Decision: continue. This revision does not repeat that choice: it deletes annotations and adds none.`

| Finding | Decision | Old text | New text |
|---|---|---|---|
| F9 (live check) | the clause is deleted; the rest of the sentence stays | "**Inconclusive, not a pass:** the tool is not in the list, which happens when it had no row before the switch." | "**Inconclusive, not a pass:** the tool is not in the list." |
| F9 (PR copy) | the same deletion; the sentence now reads the same as the live check | "Inconclusive, not a pass: the tool is not in the list, which happens when it had no row before the switch." | "Inconclusive, not a pass: the tool is not in the list." |
| F10a | the quoted UI words are dropped; no new citation | "The `restriction · <level>` words come only from `toolProvenance` (`CapabilityPanel.tsx:363-365`) in the inspect view" | "The inspect view's tool provenance words come only from `toolProvenance` (`CapabilityPanel.tsx:363-365`), in the view" |
| F10b | the line pointer is dropped | "1396 (follow-up 7: the editor's" | "follow-up 7 (the editor's" |
| F10c | sweep row 8's Prompt cell records its history hits, as the other rows do | "0" | "2 (history)" |
| F11 | the heading's parenthetical no longer lists the excluded words | the parenthetical with the word list | "(ASCII; checked by reading)" |

**PR text (the one place it changes):** in the PR's live-check paragraph, replace the Inconclusive sentence with exactly: "Inconclusive, not a pass: the tool is not in the list." Its words must be identical to the live check's Inconclusive sentence in this contract (the contract sets the label in bold; the words match). Nothing else in the PR changes.

**Sweep:** the sweep table's PR column was recounted with Grep against the template as it was before Revision 5 and stands as written; the citations the edited lines keep were read on the head and hold. Nothing else in this file changed; `src/`, the tests, the docs paragraph, DECISIONS, the trackers and the commit messages are untouched.

**What the contract proves and does not prove:** unchanged from Revision 5. No claim about the HXI is added.

**Not verified:** the round-4 reviewer's executed probes (taken from its report); the inspect view's rendered words (read, not run; the edited line no longer quotes them); the PR body as published; the commit messages as committed on the head.
