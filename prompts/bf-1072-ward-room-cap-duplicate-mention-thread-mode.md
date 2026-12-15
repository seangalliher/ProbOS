# BF-1072: the Ward Room router's cap counts the notices that pass its filters, a repeated @mention is one target, and the thread API takes the ontology's modes (#2143 C2, C3, C5)

**Drafted by:** `claude-architect` (Claude Code, Opus 5.5), 2026-12-15

**Number:** BF-1072 (allocated on #2143 in the wave 3 plan comment: slice A = C2, C3, C5; first free after BF-1071). `prompts/bf-1072*` and `tests/test_bf1072*` match nothing on this base and `git log --all --grep=BF-1072` is empty (section 11).

**Base:** `27469815374b` (main `20005080a7e6` plus wave 1, BF-1065 to BF-1067, plus wave 2, BF-1069 to BF-1071). `git diff --stat 20005080a7e6 HEAD` over the four files below is empty, so this slice applies to main with or without waves 1 and 2. Siblings on the same base: BF-1073 edits `ward_room_router.py` only in `_extract_recreation_commands` (around `:836-966`), which no SEARCH below touches; BF-1074 touches neither file of section 6.

**Status:** ready to build. **Dependencies:** none. **Estimated tests:** one new file, `tests/test_bf1072_ward_room_cap_mentions_mode.py`, 13 functions / 25 cases; one docstring edited in `tests/test_bf1056_thread_creation_responder_cap.py` (8 functions / 11 cases, unchanged).

**Design decided** in the Architect's wave 3 consult of 2026-12-15 03:13Z (#2143 comment 7722303623): C2 moves the cap into the filter loop through a keyword-only `responder_cap`; C3 dedupes on the agent id inside both finder loops, not in the parser; C5 is a `Literal` of the ontology's four modes on create and on PATCH. Inside the delegated envelope; nothing needs the Captain.

**Shared contract changed:** the request shape of `POST /api/wardroom/channels/{channel_id}/threads` and `PATCH /api/wardroom/threads/{thread_id}` (`thread_mode`). Every consumer is listed in section 4. No event payload, persisted schema or config field changes; `_route_to_agents` is private and gains a keyword-only argument with a default.

## 1. Problem

Anchors re-read on `27469815374b` (section 10).

- **C2.** `route_event` (`ward_room_router.py:425`) cuts the target list to a discuss thread's cap at `:534-539` (`target_agent_ids = target_agent_ids[:thread_max_responders]`), before `_route_to_agents` (`:656`) runs its per-target filters in the loop at `:692-772`: the AD-1343 stop (`:699-706`), the AD-614 DM exchange limit (`:708-726`), the cooldown (`:728-732`), the round (`:734-736`) and BF-236 (`:738-749`). A filtered target keeps its slot and no later target takes it. A Captain creation with cap 1 whose first target is on cooldown notifies nobody (measured in BF-1056's round 1). An @mention bypasses cooldown, round and BF-236 (`is_direct_target`, `:694-697`) and is stopped only by an agent stop (it then gets a stop notice, `:703-705`). Replies take the same path, with the cap read from the thread row (`:536-537`).
- **C3.** `find_targets` (`:968`) at `:979-983` and `find_targets_for_agent` (`:1050`) at `:1067-1071` append each mention's agent id with no membership check, so `@Forge @Forge` is two targets and two notices, and under a cap two slots. The parser keeps repeats on purpose (`callsign_grammar.py:44`, "repeats kept"; pinned by `test_bf1057_registry_aware_mentions.py:82`). The registry ignores case (`crew_profile.py:756`), so `@Forge @forge` is one agent in two spellings.
- **C5.** `CreateThreadRequest.thread_mode: str = "discuss"` (`api_models.py:216`) and `UpdateThreadRequest.thread_mode: str | None` (`:223`) accept any string. `wardroom_create_thread` passes it to `create_thread` (`routers/wardroom.py:288`) and `wardroom_update_thread` passes `model_dump(exclude_none=True)` to `update_thread` (`:322-325`); neither the service (`service.py:426-433`) nor the store (`threads.py:678`, the allowed keys) checks the value. The router's only rules are `== "inform"` (no routing, `:493`) and `== "discuss"` (capped, `:538`), so a stored `"chat"`, `""` or `"Discuss"` routes to every target with no cap. The ontology lists four modes (`config/ontology/communication.yaml:29-53`: inform, discuss, action, announce).

## 2. Solution

- **C2.** `route_event` computes `responder_cap` exactly as it chose the cut (discuss and above 0, else 0) and passes it to `_route_to_agents` by keyword; the cut is deleted. `_route_to_agents(..., *, responder_cap: int = 0)` breaks out of the filter loop right after the append that brings `len(eligible)` to the cap. Targets after that point are never visited (no stop notice, no AD-1346 shadow decision, no AD-1343 refusal count), as the cut guaranteed before. Result: a capped creation or reply notifies min(cap, eligible); a stopped @mention gets its stop notice and takes no slot.
- **C3.** In both finder loops the append condition gains `and resolved["agent_id"] not in target_ids`. The event's `mentions` keep their shape.
- **C5.** One module alias `WardRoomThreadMode = Literal["inform", "discuss", "action", "announce"]` in `api_models.py`, used by both request models. FastAPI answers another value with 422 before the handler runs.

**Rejected (one line each).** Truncating `eligible` after the loop (it visits members past the cap: stop notices and refusal counts for targets the cap excludes; mutant M3). Deduplicating in `find_mentions` (changes the event payload BF-1057 pins). Counting admitted dispatches instead of eligible notices (Phase 2 runs after the loop and Captain dispatches are concurrent by BF-193's intent; follow-up F1). Validating in `WardRoomService.create_thread` (in-process callers create `multi_agent` and `memory_query` threads: `multi_agent.py:92`, `social_memory.py:77,104`). Building the `Literal` from the ontology file at import (a file read in the model module for four stable values; test N8 reads the ontology instead, so drift fails a test).

## 3. Decisions

- **D1.** The cap counts the notices that pass every filter in Phase 1, the DM exchange limit included (a DM thread has cap 0 in practice; the rule is uniform).
- **D2.** A notice the bus refuses (BF-771 denial, BF-815 non-admission) still uses its slot: Phase 2 is unchanged. Named blind spot; F1.
- **D3.** In AD-1347's work-notice shape (cap = the number named), a stopped named member's slot passes to the next eligible target, which may be a peer the notice does not name. This follows from the consult's rule ("a stopped member no longer uses a slot"); AgentWork is off by default (`config.py:3606`), so no vessel reaches it today. Pinned by N2b so the consequence is visible; F5.
- **D4.** The API's modes are exactly the ontology's four. `multi_agent` and `memory_query` stay in-process modes; the API refuses them.

## 4. Consumers (by enumeration; section 11 shows the commands)

**`_route_to_agents` (signature gains a keyword-only argument with a default; every caller below passes positionally or by its existing keywords, so none changes):**

| Test | Why it is a consumer |
|---|---|
| `test_bf193_parallel_captain_dispatch.py` (6 calls, `:82-248`) | direct positional calls; Phase 2 concurrency |
| `test_bf201_thread_post_cap.py` (6 calls, `:80-209`) | direct calls; the BF-201 early return precedes the loop |
| `test_bf236_dispatch_dedup_gate.py` (`_route_args` `:40`, calls `:73-190`; `route_event` with a thread detail `:204`) | keyword calls; the BF-236 filter |
| `test_ad1343_agent_stop.py:1078` | direct keyword call; stop notice and refusal |
| `test_ad1346_admission_shadow_routing.py:115` | direct call; shadow decisions per visited target |
| `test_bf771_intent_authorization.py:621` | direct call; Phase 2 denial (D2) |
| `test_bf810_811_consumers.py:101` | direct call |
| `test_bf190_bf191_route_evaluate.py:26,34,42` (`inspect.getsource`) | requires `now = time.time()` in `_route_to_agents`, forbids it in `route_event`, forbids `import time as _time`; section 6 adds none of these |
| `tests/fixtures/ad1343_seam_registry.py:26,51,101,210`, read by `test_ad1343_stop_seam_inventory.py` (`:127-131`: `active_stop` before `count_posts_by_author` and `dispatch_async`) and `test_ad1343_seam_registry.py` | AST census of `_route_to_agents`; section 6 adds no call and keeps `active_stop` first |

**`route_event` and the cap:**

| Test | Why |
|---|---|
| `test_bf1056_thread_creation_responder_cap.py` T1-T8 | creation cap; every case keeps its result (T1: Forge and LaForge eligible, cap reached before Tucker; T5/T7: Forge first eligible; T4/T6/T8: no cap). T6's docstring says the API passes `thread_mode` unvalidated: edited (P-T56-1) |
| `test_bf1057_registry_aware_mentions.py:306-314` | routes AD-1347's notice with cap 2; both named are eligible, unchanged |
| `test_ward_room_agents.py:839-859` | cap 2 over five agents, asserts `<= 2`; holds |
| `test_ad616_router_hot_path.py:25` (getsource of `route_event`, forbids `list_channels`) | section 6 adds none |
| `test_ad623_dm_convergence.py` (7 `route_event` calls) | the route path after the deleted cut (DM threads, cap 0) |

**`find_targets` / `find_targets_for_agent`:** `test_ad621_channel_visibility.py:170` (mentions `["Horizon"]`) and `:496,508` (getsource: requires `in _subscribed_ids`, kept); `test_ward_room_agents.py` (8 calls; no repeated name); `test_promotion_post_identity.py:239` (`mentions=[]`); `test_bf156_dm_delivery.py:56,68` and `test_bf157_mention_response.py:13,20,45` (`read_text` of the router: `'channel.channel_type == "dm"'`, `'channel.channel_type != "dm"'`, `"is_direct_target"`, `"mentioned_agent_ids"`, `'"was_mentioned"'`, all kept).

**`CreateThreadRequest` / `UpdateThreadRequest` (the shared API shape):**

| Consumer | What it sends | After C5 |
|---|---|---|
| `src/probos/routers/wardroom.py:278,318` | the two routes | unchanged code; 422 for another mode |
| `src/probos/api.py:37` | re-export import | unchanged |
| `src/probos/routers/threads.py:64,73` | same-named classes for chat threads, no `thread_mode` field (0 hits) | not affected |
| HXI `ui/src/components/wardroom/WardRoomThreadList.tsx:21-29` | create with no `thread_mode` | default `discuss`, unchanged |
| HXI `ui/src/components/bridge/FullSystem.tsx:105-108`, `BridgeSystem.tsx:190-193` | PATCH `{locked}` only | unchanged |
| HXI types `ui/src/store/types.ts:601` | the read type of a thread (`'inform' \| 'discuss' \| 'action' \| 'multi_agent'`) | response shape, not the request; F2 |
| `tests/test_api_wardroom.py:177-191,227-236` | create `inform`/`discuss`, PATCH `discuss` | valid, unchanged |
| `tests/test_bf903_ward_room_scope.py:321-324` | create with no mode (expects 403 from the service) | default passes validation; unchanged |
| `tests/test_ad1360_s2b_entry_chains.py:175` | constructs `CreateThreadRequest` without a mode, calls the route function | unchanged |
| `tests/test_bf1056...:191` | T6 docstring names the unvalidated API | edited (P-T56-1) |

No other HTTP client of these routes exists in `src`, `scripts`, `config` or `ui/src` (section 11). No exception handler in `src` remaps `RequestValidationError` for these routes (`api.py:224,244` handle other types; `routers/audio.py`, `routers/lessons.py` catch it locally for their own routes).

## 5. Tests

New file `tests/test_bf1072_ward_room_cap_mentions_mode.py`. Router rig: the real `WardRoomService` (tmp_path), the real `WardRoomRouter`, the real `CallsignRegistry` (profiles loaded, registry bound) and a real `AgentStopService` passed as `agent_stops=`, built as BF-1056 builds them; stand-ins Forge (`builder`), LaForge (`engineering_officer`), Tucker (`training_officer`), all subscribed to Engineering, registry order Forge, LaForge, Tucker; the bus records each intent and returns `DispatchAdmission(True, route="queue")`. API rig: the real app (`create_app` over a `MagicMock(spec=ProbOSRuntime)` holding a real `WardRoomService`), driven by `httpx.AsyncClient` over `ASGITransport` in the test's loop. Cleanup by `async with` helpers (the file adds no fixture).

**Premises, checked by reading the code they drive:**
- P1. A Captain creation with no mention in a department channel targets the subscribed crew in registry order (`find_targets` `:1009-1035`); the stand-in types are crew (`crew_utils.py:76`, as BF-1056 T5 proves with the same types).
- P2. Captain cooldown is 30 s (`:72`, `:608`); `update_cooldown` sets now (`:253-255`), so `now - last < 30` skips Forge (`:729-732`) unless he is a direct target.
- P3. `active_stop` answers only for a real `AgentStopService` (`agent_stop.py:574`); `issue_stop` puts the record in memory before writing (`:424-425`); a stopped direct target gets one `[System] <id[:8]> is stopped by the Captain's order ...` post (`ward_room_router.py:313-334`, `agent_stop.py:258-264`; the stand-ins have no `callsign`, so the name is `agent_id[:8]`); `refused_counts` is `{}` until `refusal` is called (`:389-404`).
- P4. The thread-created event carries `max_responders`, `thread_mode`, `mentions`, `thread_id` (BF-1056 T1, `threads.py:532-543`); a post event carries no `max_responders` (`messages.py:280-288`), so a reply's cap is the row's (`:535-537`).
- P5. `route_event_coalesced` routes a creation at once and delays a post (`:372-375`), so N3 calls `route_event`.
- P6. Pydantic's literal error has loc `("body", "thread_mode")` for a body model; FastAPI answers 422 before the handler (no handler remaps it, section 4).

| # | Test | Red at base (fails with) | Green at head because |
|---|---|---|---|
| N1 | `test_a_target_on_cooldown_leaves_its_slot_to_the_next_at_creation` (Captain, cap 1, Forge on cooldown) | `assert [] == [('laforge-000000000000', False)]` (cut to Forge, Forge filtered) | Forge skipped, LaForge is the first eligible |
| N2 | `test_a_stopped_named_member_takes_no_slot_and_its_thread_is_told` (Captain `@Forge @LaForge`, cap 1, Forge stopped) | stop-notice premise passes, then `assert [] == [('laforge-000000000000', True)]` | Forge's stop notice posted, LaForge takes the slot |
| N2b | `test_a_work_notice_whose_named_member_is_stopped_gives_the_slot_to_a_peer` (system author, AD-1347 body, cap 2, Forge stopped) | `[('laforge…', True)] == [('laforge…', True), ('tucker…', False)]` | D3 |
| N3 | `test_a_reply_follows_the_same_rule` (Captain reply, thread cap 1, Forge on cooldown) | `assert [] == [('laforge-000000000000', False)]` | the reply path passes the row's cap |
| N4 | `test_a_target_past_the_cap_is_not_visited` (Captain `@Forge @LaForge`, cap 1, LaForge stopped) | green at base (the cut never visited LaForge) | the break; kills M3 |
| N5 | `test_a_name_written_twice_gets_one_notice` (`@Forge @Forge`, no cap; premise: event mentions `["Forge", "Forge"]`) | `[('forge…', True), ('forge…', True)] == [('forge…', True)]` | `find_targets` dedupe |
| N5b | `test_a_repeated_name_takes_one_slot_under_a_cap` (`@Forge @Forge @LaForge`, cap 2) | `[('forge…', True), ('forge…', True)] == [('forge…', True), ('laforge…', True)]` | dedupe, then the cap |
| N6 | `test_one_agent_named_in_two_spellings_is_one_target[find_targets]`, `[find_targets_for_agent]` (mentions `["Forge", "forge"]`) | `['forge…', 'forge…'] == ['forge…']`; `['forge…', 'forge…', 'laforge…', 'tucker…'] == ['forge…', 'laforge…', 'tucker…']` | id-level dedupe in each finder |
| N7 | `test_the_api_refuses_a_thread_mode_outside_the_ontology_at_creation[chat, memory_query, multi_agent, Discuss, ""]` | `assert 200 == 422` (x5) | `Literal` on create |
| N8 | `test_the_api_takes_each_ontology_mode_at_creation[inform, discuss, action, announce]` (ids read from `communication.yaml`) | green at base | each is in the `Literal`; a mode added to the ontology alone turns it red |
| N9 | `test_the_api_refuses_a_thread_mode_outside_the_ontology_on_patch[chat, memory_query]` | `assert 200 == 422` (x2) | `Literal` on PATCH; the row keeps `discuss` |
| N10 | `test_the_api_takes_each_ontology_mode_on_patch[...four...]` | green at base | as N8 |
| N11 | `test_a_creation_without_a_mode_is_a_discuss_thread` (the HXI's body) | green at base | default `discuss` kept |

**Red-first count.** New file on the base `src`: 25 cases, 15 red (N1, N2, N2b, N3, N5, N5b, N6 x2, N7 x5, N9 x2), 10 green (N4, N8 x4, N10 x4, N11). Edited existing tests: 0 red (P-T56-1 is a docstring; `test_bf1056` stays 11 passed).

**Proves:** across the real router, ward room and stop service, the cap counts eligible notices on creation and reply, a stopped mention keeps its stop notice and frees its slot, targets past the cap are not visited, a repeated or re-cased mention is one target in both finders while the event keeps its mentions, and the real app refuses a mode outside the ontology's four on create and PATCH without storing it. **Does not prove:** Phase 2 behaviour under a cap (D2), the JetStream delivery path (in process only), earned-agency gating with low trust (trust 0.95 in the rig), what stored rows with other modes do on the vessel (probe 6), or what the stop notice's own routing pass does afterwards (it notifies the next member again and spends an agent round, with or without a cap: F8).

## 6. Implementation

Each SEARCH occurs exactly once in its base file. All three edited files are `i/lf w/crlf`; keep LF. The new test file is LF.

### Section 1: `src/probos/ward_room_router.py`

**P-WRR-1** (`:534-539`, `route_event`: the cut becomes the cap value)

SEARCH:
```python
        # AD-424: Apply responder cap for DISCUSS threads
        thread_max_responders = data.get("max_responders", 0)
        if thread_detail and "thread" in thread_detail:
            thread_max_responders = thread_detail["thread"].get("max_responders", 0)
        if thread_mode == "discuss" and thread_max_responders > 0:
            target_agent_ids = target_agent_ids[:thread_max_responders]
```

REPLACE:
```python
        # AD-424: the responder cap of a DISCUSS thread. BF-1072 (#2143 C2): _route_to_agents counts it on the
        # notices that pass its filters, so a filtered target leaves no slot empty.
        thread_max_responders = data.get("max_responders", 0)
        if thread_detail and "thread" in thread_detail:
            thread_max_responders = thread_detail["thread"].get("max_responders", 0)
        responder_cap = thread_max_responders if thread_mode == "discuss" and thread_max_responders > 0 else 0
```

**P-WRR-2** (`:645-650`, the call)

SEARCH:
```python
            await self._route_to_agents(
                target_agent_ids, is_captain, is_agent_post,
                mentioned_agent_ids, channel, thread_id, channel_id,
                event_type, title, author_id, data, thread_context,
                cooldown, current_round, round_participants, thread_detail,
            )
```

REPLACE:
```python
            await self._route_to_agents(
                target_agent_ids, is_captain, is_agent_post,
                mentioned_agent_ids, channel, thread_id, channel_id,
                event_type, title, author_id, data, thread_context,
                cooldown, current_round, round_participants, thread_detail,
                responder_cap=responder_cap,
            )
```

**P-WRR-3** (`:661-667`, the signature and docstring of `_route_to_agents`; the em dashes are in the file)

SEARCH:
```python
        cooldown, current_round, round_participants, thread_detail=None,
    ):
        """Route intents to target agents — extracted for BF-188 try/finally.

        BF-193: Three-phase structure — pre-filter, dispatch, process.
        Captain messages dispatch concurrently; non-Captain sequential.
        """
```

REPLACE:
```python
        cooldown, current_round, round_participants, thread_detail=None,
        *, responder_cap: int = 0,
    ):
        """Route intents to target agents — extracted for BF-188 try/finally.

        BF-193: Three-phase structure — pre-filter, dispatch, process.
        Captain messages dispatch concurrently; non-Captain sequential.

        BF-1072 (#2143 C2): a ``responder_cap`` above 0 (AD-424's cap of a discuss thread) ends Phase 1 once that many
        notices have passed the filters; the targets after that point are not visited. 0 is no cap.
        """
```

**P-WRR-4** (`:772-775`, the break after the append)

SEARCH:
```python
            eligible.append((agent_id, intent))

        if not eligible:
            return
```

REPLACE:
```python
            eligible.append((agent_id, intent))
            # BF-1072 (#2143 C2): the cap counts these notices, so a target the filters above skip takes no slot.
            if responder_cap > 0 and len(eligible) >= responder_cap:
                break

        if not eligible:
            return
```

**P-WRR-5** (`:978-985`, `find_targets`)

SEARCH:
```python
        # 1. @mentioned agents always get notified
        if mentions:
            for callsign in mentions:
                resolved = self._callsign_registry.resolve(callsign)
                if resolved and resolved["agent_id"] and resolved["agent_id"] != author_id:
                    target_ids.append(resolved["agent_id"])

        # BF-016a: If Captain @mentions specific agents, only target those.
```

REPLACE:
```python
        # 1. @mentioned agents always get notified
        if mentions:
            for callsign in mentions:
                resolved = self._callsign_registry.resolve(callsign)
                # BF-1072 (#2143 C3): one target per agent, however often or in whatever case it is named.
                if (resolved and resolved["agent_id"] and resolved["agent_id"] != author_id
                        and resolved["agent_id"] not in target_ids):
                    target_ids.append(resolved["agent_id"])

        # BF-016a: If Captain @mentions specific agents, only target those.
```

**P-WRR-6** (`:1066-1073`, `find_targets_for_agent`)

SEARCH:
```python
        # 1. @mentioned agents always get notified
        if mentions:
            for callsign in mentions:
                resolved = self._callsign_registry.resolve(callsign)
                if resolved and resolved["agent_id"] and resolved["agent_id"] != author_id:
                    target_ids.append(resolved["agent_id"])

        # 2. DM channel: notify the other participant
```

REPLACE:
```python
        # 1. @mentioned agents always get notified
        if mentions:
            for callsign in mentions:
                resolved = self._callsign_registry.resolve(callsign)
                # BF-1072 (#2143 C3): one target per agent, however often or in whatever case it is named.
                if (resolved and resolved["agent_id"] and resolved["agent_id"] != author_id
                        and resolved["agent_id"] not in target_ids):
                    target_ids.append(resolved["agent_id"])

        # 2. DM channel: notify the other participant
```

### Section 2: `src/probos/api_models.py`

`Literal` is already imported (`:8`).

**P-API-1** (`:211-217`, the alias and `CreateThreadRequest`)

SEARCH:
```python
class CreateThreadRequest(BaseModel):
    author_id: str
    title: str
    body: str
    author_callsign: str = ""
    thread_mode: str = "discuss"      # AD-424
    max_responders: int = 0           # AD-424
```

REPLACE:
```python
#: BF-1072 (#2143 C5): the thread modes the Ward Room API accepts, the ontology's (config/ontology/communication.yaml
#: ``thread_modes``). multi_agent and memory_query are created in process only, never through this API.
WardRoomThreadMode = Literal["inform", "discuss", "action", "announce"]


class CreateThreadRequest(BaseModel):
    author_id: str
    title: str
    body: str
    author_callsign: str = ""
    thread_mode: WardRoomThreadMode = "discuss"  # AD-424
    max_responders: int = 0           # AD-424
```

**P-API-2** (`:220-223`, `UpdateThreadRequest`)

SEARCH:
```python
class UpdateThreadRequest(BaseModel):
    """AD-424: Captain thread management."""
    locked: bool | None = None
    thread_mode: str | None = None     # "inform" | "discuss" | "action"
```

REPLACE:
```python
class UpdateThreadRequest(BaseModel):
    """AD-424: Captain thread management."""
    locked: bool | None = None
    thread_mode: WardRoomThreadMode | None = None  # BF-1072 (#2143 C5): the ontology's four modes
```

### Section 3: `tests/test_bf1056_thread_creation_responder_cap.py`

**P-T56-1** (`:190-191`, T6's docstring; the test body is unchanged)

SEARCH:
```python
    """AD-424 caps only discuss threads, at creation as on replies. The Captain API passes thread_mode unvalidated
    (CreateThreadRequest) and social_memory sends memory_query with a cap; such a creation with cap 1 notifies all."""
```

REPLACE:
```python
    """AD-424 caps only discuss threads, at creation as on replies. The Captain API takes action (one of the
    ontology's four modes, BF-1072) and social_memory sends memory_query with a cap in process; such a creation with
    cap 1 notifies all."""
```

### Section 4: `tests/test_bf1072_ward_room_cap_mentions_mode.py` (new file, full)

```python
"""BF-1072 (#2143 C2, C3, C5): the Ward Room router's responder cap counts the notices that pass its filters, a name
written twice is one target, and the thread API takes only the ontology's thread modes.

Contract: prompts/bf-1072-ward-room-cap-duplicate-mention-thread-mode.md. The router tests run the real
WardRoomService on tmp_path, the real WardRoomRouter, the real CallsignRegistry and a real AgentStopService, built as
tests/test_bf1056_thread_creation_responder_cap.py builds them. Forge and LaForge (Engineering) and Tucker (a
cross-department member, AD-621) are stand-ins subscribed to the Engineering channel, in that registry order. The bus
records each notice and admits it. The API tests drive the real app over a real WardRoomService through httpx in the
test's own loop. No LLM runs and no test waits on the clock.
"""

from __future__ import annotations

import contextlib
from collections.abc import AsyncIterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest
import yaml

from probos.agent_stop import AgentStopService
from probos.api import create_app
from probos.config import SystemConfig
from probos.crew_profile import CallsignRegistry
from probos.runtime import ProbOSRuntime
from probos.types import DispatchAdmission
from probos.ward_room.service import WardRoomService
from probos.ward_room_router import WardRoomRouter

_THREAD_EVENT = "ward_room_thread_created"
_POST_EVENT = "ward_room_post_created"
# The shape of AgentWorkRunner._announce's body (agent_work_runner.py), as BF-1056 writes it.
_WORK_NOTICE = (
    '@Forge @LaForge Pulaski asks engineering for work with event_log_query: "Coolant log". Reason: audit. '
    "Work item wi-1. To take it, reply in this thread with [CLAIM_WORK wi-1]."
)
_COMMUNICATION = Path(__file__).absolute().parents[1] / "config" / "ontology" / "communication.yaml"
#: The ontology's thread modes, read at collection: a mode added there and not to the API turns N8 and N10 red.
_ONTOLOGY_MODES = [mode["id"] for mode in yaml.safe_load(_COMMUNICATION.read_text(encoding="utf-8"))["thread_modes"]]
_STOP_REASON = "BF-1072 test"


@contextlib.asynccontextmanager
async def _rig(tmp_path: Path) -> AsyncIterator[SimpleNamespace]:
    """The real Ward Room, router, callsign registry and stop service; Forge, LaForge and Tucker subscribed to
    Engineering. Both services are stopped when the block ends, a failed assertion included."""
    events: list[tuple[str, dict[str, Any]]] = []
    ward_room = WardRoomService(
        db_path=str(tmp_path / "ward_room.db"),
        emit_event=lambda event_type, data: events.append((getattr(event_type, "value", event_type), dict(data))),
    )
    stops = AgentStopService(data_dir=tmp_path / "stops")
    await ward_room.start()
    try:
        await stops.start()
        try:
            forge = SimpleNamespace(
                id="forge-00000000000000", agent_type="builder", is_alive=True, handle_intent=AsyncMock(),
            )
            laforge = SimpleNamespace(
                id="laforge-000000000000", agent_type="engineering_officer", is_alive=True, handle_intent=AsyncMock(),
            )
            tucker = SimpleNamespace(
                id="tucker-0000000000000", agent_type="training_officer", is_alive=True, handle_intent=AsyncMock(),
            )
            agents = [forge, laforge, tucker]  # registry order: the first target is the one a cut before the filters kept
            registry = MagicMock()
            registry.all.return_value = agents
            registry.get.side_effect = lambda agent_id: next((a for a in agents if a.id == agent_id), None)
            registry.get_by_pool.side_effect = lambda pool: [a for a in agents if a.agent_type == pool]
            callsigns = CallsignRegistry()
            callsigns.load_from_profiles()
            callsigns.bind_registry(registry)
            sent: list[Any] = []

            async def dispatch_async(intent: Any, **kwargs: Any) -> DispatchAdmission:
                sent.append(intent)
                return DispatchAdmission(True, route="queue")

            bus = MagicMock()
            bus.dispatch_async = dispatch_async
            trust = MagicMock()
            trust.get_score.return_value = 0.95
            router = WardRoomRouter(
                ward_room=ward_room, registry=registry, intent_bus=bus, trust_network=trust, ontology=None,
                callsign_registry=callsigns, episodic_memory=None, event_emitter=MagicMock(), event_log=AsyncMock(),
                config=SystemConfig(), notify_fn=None, agent_stops=stops,
            )
            channel = await ward_room.get_channel_by_department("engineering")
            assert channel is not None  # made by WardRoomService.start
            for agent in agents:
                await ward_room.subscribe(agent.id, channel.id)
            await router.populate_membership_cache()
            yield SimpleNamespace(
                ward_room=ward_room, router=router, stops=stops, events=events, sent=sent, channel=channel,
                forge=forge, laforge=laforge, tucker=tucker,
            )
        finally:
            await stops.stop()
    finally:
        await ward_room.stop()


async def _create(rig: SimpleNamespace, author_id: str, author_callsign: str, body: str, **kwargs: Any) -> dict[str, Any]:
    """Create one thread through the real service and return the thread-created event it emitted."""
    await rig.ward_room.create_thread(
        rig.channel.id, author_id, "Coolant loop", body, author_callsign=author_callsign, **kwargs,
    )
    [created] = [data for name, data in rig.events if name == _THREAD_EVENT]
    rig.events.clear()
    return created


def _notices(rig: SimpleNamespace) -> list[tuple[str, bool]]:
    """Each notice in the order sent, as (recipient, was_mentioned)."""
    assert {i.intent for i in rig.sent} <= {"ward_room_notification"}
    return [(i.target_agent_id, i.params["was_mentioned"]) for i in rig.sent]


async def _stop_notices(rig: SimpleNamespace, thread_id: str) -> list[str]:
    """The bodies of the posts the router wrote into the thread as the system."""
    detail = await rig.ward_room.get_thread(thread_id)
    return [post["body"] for post in detail["posts"] if post["author_id"] == "system"]


async def test_a_target_on_cooldown_leaves_its_slot_to_the_next_at_creation(tmp_path: Path) -> None:
    """C2: a Captain thread with cap 1 and no @mention, Forge (the first target) on cooldown. The cap counts the
    notices that pass the filters, so LaForge takes the slot; before, the list was cut to Forge and nobody was told."""
    async with _rig(tmp_path) as rig:
        created = await _create(rig, "captain", "Captain", "Coolant loop status, anyone?", max_responders=1)
        assert (created["max_responders"], created["thread_mode"], created["mentions"]) == (1, "discuss", [])  # premise
        rig.router.update_cooldown(rig.forge.id)
        await rig.router.route_event_coalesced(_THREAD_EVENT, created)
        assert _notices(rig) == [(rig.laforge.id, False)]


async def test_a_stopped_named_member_takes_no_slot_and_its_thread_is_told(tmp_path: Path) -> None:
    """C2 with AD-1343: a Captain thread naming Forge and LaForge with cap 1, Forge stopped. Forge's stop notice is
    posted in the thread, and LaForge takes the slot."""
    async with _rig(tmp_path) as rig:
        await rig.stops.issue_stop(rig.forge.id, reason=_STOP_REASON)
        created = await _create(rig, "captain", "Captain", "@Forge @LaForge coolant loop status?", max_responders=1)
        assert (created["max_responders"], created["mentions"]) == (1, ["Forge", "LaForge"])  # premise
        await rig.router.route_event_coalesced(_THREAD_EVENT, created)
        [notice] = await _stop_notices(rig, created["thread_id"])
        assert notice.startswith("[System] forge-00 is stopped by the Captain's order")
        assert _notices(rig) == [(rig.laforge.id, True)]


async def test_a_work_notice_whose_named_member_is_stopped_gives_the_slot_to_a_peer(tmp_path: Path) -> None:
    """D3, the decided consequence for AD-1347's shape (Ship's Computer author, cap = the number named): with Forge
    stopped, his slot passes to the next eligible target, Tucker, a subscribed peer the notice does not name; the stop
    notice still tells the thread. AgentWorkConfig is off by default, so no vessel reaches this today."""
    async with _rig(tmp_path) as rig:
        await rig.stops.issue_stop(rig.forge.id, reason=_STOP_REASON)
        created = await _create(rig, "system", "Ship's Computer", _WORK_NOTICE, max_responders=2)
        assert (created["max_responders"], created["mentions"]) == (2, ["Forge", "LaForge"])  # premise
        await rig.router.route_event_coalesced(_THREAD_EVENT, created)
        assert len(await _stop_notices(rig, created["thread_id"])) == 1
        assert _notices(rig) == [(rig.laforge.id, True), (rig.tucker.id, False)]


async def test_a_reply_follows_the_same_rule(tmp_path: Path) -> None:
    """C2 on the reply path: the cap of a stored discuss thread is read from its row. A Captain reply in a thread
    with cap 1, Forge on cooldown, notifies LaForge."""
    async with _rig(tmp_path) as rig:
        created = await _create(rig, "captain", "Captain", "Coolant loop status, anyone?", max_responders=1)
        await rig.ward_room.create_post(created["thread_id"], "captain", "Any news?", author_callsign="Captain")
        [posted] = [data for name, data in rig.events if name == _POST_EVENT]
        rig.events.clear()
        assert "max_responders" not in posted  # premise: the reply's cap comes from the thread row
        rig.router.update_cooldown(rig.forge.id)
        await rig.router.route_event(_POST_EVENT, posted)  # the coalesced entry would delay a post by its window
        assert _notices(rig) == [(rig.laforge.id, False)]


async def test_a_target_past_the_cap_is_not_visited(tmp_path: Path) -> None:
    """The loop stops once the cap is reached, so a stopped member named after it is not asked: no stop notice and
    no refusal counted. Filtering every target and cutting afterwards would post LaForge's stop notice."""
    async with _rig(tmp_path) as rig:
        issued = await rig.stops.issue_stop(rig.laforge.id, reason=_STOP_REASON)
        created = await _create(rig, "captain", "Captain", "@Forge @LaForge coolant loop status?", max_responders=1)
        await rig.router.route_event_coalesced(_THREAD_EVENT, created)
        assert _notices(rig) == [(rig.forge.id, True)]
        assert await _stop_notices(rig, created["thread_id"]) == []
        assert rig.stops.refused_counts(issued.record.stop_id) == {}


async def test_a_name_written_twice_gets_one_notice(tmp_path: Path) -> None:
    """C3: "@Forge @Forge" is one target. The thread-created event keeps both mentions: the router drops the repeat,
    not the parser."""
    async with _rig(tmp_path) as rig:
        created = await _create(rig, "captain", "Captain", "@Forge @Forge coolant loop status?")
        assert created["mentions"] == ["Forge", "Forge"]  # the event's shape is unchanged
        await rig.router.route_event_coalesced(_THREAD_EVENT, created)
        assert _notices(rig) == [(rig.forge.id, True)]


async def test_a_repeated_name_takes_one_slot_under_a_cap(tmp_path: Path) -> None:
    """C2 with C3: "@Forge @Forge @LaForge" with cap 2 notifies Forge and LaForge once each."""
    async with _rig(tmp_path) as rig:
        created = await _create(
            rig, "captain", "Captain", "@Forge @Forge @LaForge coolant loop status?", max_responders=2,
        )
        assert (created["max_responders"], created["mentions"]) == (2, ["Forge", "Forge", "LaForge"])  # premise
        await rig.router.route_event_coalesced(_THREAD_EVENT, created)
        assert _notices(rig) == [(rig.forge.id, True), (rig.laforge.id, True)]


@pytest.mark.parametrize(
    ("finder", "expected"),
    [("find_targets", ["forge"]), ("find_targets_for_agent", ["forge", "laforge", "tucker"])],
)
async def test_one_agent_named_in_two_spellings_is_one_target(
    tmp_path: Path, finder: str, expected: list[str],
) -> None:
    """C3 on the agent id each name maps to, in both target finders: "Forge" and "forge" name one agent (the callsign
    registry ignores case), so a check on the text as written would keep both."""
    async with _rig(tmp_path) as rig:
        targets = getattr(rig.router, finder)(rig.channel, "system", mentions=["Forge", "forge"])
        assert targets == [getattr(rig, name).id for name in expected]


@contextlib.asynccontextmanager
async def _api(tmp_path: Path) -> AsyncIterator[SimpleNamespace]:
    """The real app over a real WardRoomService, called through httpx in the test's own loop."""
    ward_room = WardRoomService(db_path=str(tmp_path / "ward_room.db"))
    await ward_room.start()
    try:
        runtime = MagicMock(spec=ProbOSRuntime)
        runtime.ward_room = ward_room
        runtime.add_event_listener = MagicMock()
        runtime._data_dir = None  # create_app makes model folders under a truthy data directory (api.py:441-447)
        runtime.data_dir = None
        channel = (await ward_room.list_channels())[0]
        transport = httpx.ASGITransport(app=create_app(runtime))
        async with httpx.AsyncClient(transport=transport, base_url="http://probos.test") as client:
            yield SimpleNamespace(client=client, ward_room=ward_room, channel=channel)
    finally:
        await ward_room.stop()


@pytest.mark.parametrize("mode", ["chat", "memory_query", "multi_agent", "Discuss", ""])
async def test_the_api_refuses_a_thread_mode_outside_the_ontology_at_creation(tmp_path: Path, mode: str) -> None:
    """C5: a mode outside the ontology's four is refused with 422 and nothing is stored. Before, it was stored and,
    being neither inform nor discuss, routed to every target with no cap. memory_query and multi_agent are created
    in process only."""
    async with _api(tmp_path) as api:
        response = await api.client.post(
            f"/api/wardroom/channels/{api.channel.id}/threads",
            json={"author_id": "captain", "title": "Mode probe", "body": "b", "thread_mode": mode},
        )
        assert response.status_code == 422, response.text
        assert [error["loc"] for error in response.json()["detail"]] == [["body", "thread_mode"]]
        assert "Mode probe" not in [t.title for t in await api.ward_room.list_threads(api.channel.id)]


@pytest.mark.parametrize("mode", _ONTOLOGY_MODES)
async def test_the_api_takes_each_ontology_mode_at_creation(tmp_path: Path, mode: str) -> None:
    """C5: each mode of config/ontology/communication.yaml is accepted and stored as sent."""
    async with _api(tmp_path) as api:
        response = await api.client.post(
            f"/api/wardroom/channels/{api.channel.id}/threads",
            json={"author_id": "captain", "title": "Mode probe", "body": "b", "thread_mode": mode},
        )
        assert response.status_code == 200, response.text
        assert response.json()["thread_mode"] == mode


async def test_a_creation_without_a_mode_is_a_discuss_thread(tmp_path: Path) -> None:
    """The HXI's call (WardRoomThreadList.tsx sends no thread_mode) still creates a discuss thread."""
    async with _api(tmp_path) as api:
        response = await api.client.post(
            f"/api/wardroom/channels/{api.channel.id}/threads",
            json={"author_id": "captain", "title": "No mode", "body": "b", "author_callsign": "Captain"},
        )
        assert response.status_code == 200, response.text
        assert response.json()["thread_mode"] == "discuss"


@pytest.mark.parametrize("mode", ["chat", "memory_query"])
async def test_the_api_refuses_a_thread_mode_outside_the_ontology_on_patch(tmp_path: Path, mode: str) -> None:
    """C5 on PATCH: the same 422, and the stored mode is unchanged."""
    async with _api(tmp_path) as api:
        thread = await api.ward_room.create_thread(api.channel.id, "captain", "Patch probe", "b", author_callsign="Captain")
        response = await api.client.patch(f"/api/wardroom/threads/{thread.id}", json={"thread_mode": mode})
        assert response.status_code == 422, response.text
        assert [error["loc"] for error in response.json()["detail"]] == [["body", "thread_mode"]]
        detail = await api.ward_room.get_thread(thread.id)
        assert detail["thread"]["thread_mode"] == "discuss"


@pytest.mark.parametrize("mode", _ONTOLOGY_MODES)
async def test_the_api_takes_each_ontology_mode_on_patch(tmp_path: Path, mode: str) -> None:
    """C5 on PATCH: each ontology mode is accepted and stored."""
    async with _api(tmp_path) as api:
        thread = await api.ward_room.create_thread(api.channel.id, "captain", "Patch probe", "b", author_callsign="Captain")
        response = await api.client.patch(f"/api/wardroom/threads/{thread.id}", json={"thread_mode": mode})
        assert response.status_code == 200, response.text
        assert response.json()["thread_mode"] == mode
```

## 7. Mutation table (to execute; not run)

| # | Mutant (on the overlay of section 6) | Killers |
|---|---|---|
| M1 | P-WRR-1: restore the cut (`if thread_mode == "discuss" and thread_max_responders > 0: target_agent_ids = target_agent_ids[:thread_max_responders]`) beside the new line | N1, N3 (`[] == [(laforge, False)]`), N2, N2b |
| M2 | P-WRR-2: delete `responder_cap=responder_cap,` | BF-1056 T1 (`len(sent) == 2` gets 3), T5, T7; N1 (`[(laforge, False), (tucker, False)]`) |
| M3 | P-WRR-4: replace the `if ... break` by `eligible = eligible[:responder_cap] if responder_cap > 0 else eligible` after the loop | N4 (LaForge is visited: his stop notice is posted, `[...] == []` fails, and his refusal count is a non-empty dict, not `{}`) |
| M4 | P-WRR-4: `>=` -> `>` | BF-1056 T5 (two notices), N1 (`[(laforge, False), (tucker, False)]`) |
| M5 | P-WRR-1: drop `thread_mode == "discuss" and` | BF-1056 T6 (action and memory_query with cap 1 notify one, not three) |
| M6 | P-WRR-1: the whole conditional replaced by `responder_cap = thread_max_responders` | BF-1056 T6 (as M5). Not killed by T8 `[-1]`: `-1 > 0` is false at the break, so -1 behaves as 0 either way |
| M7 | P-WRR-5: delete `and resolved["agent_id"] not in target_ids` | N5, N5b, N6[find_targets] |
| M8 | P-WRR-6: delete `and resolved["agent_id"] not in target_ids` | N6[find_targets_for_agent] |
| M9 | the dedupe moved into the parser: `find_mentions` returns `list(dict.fromkeys(...))` (`callsign_grammar.py:45`), P-WRR-5/6 reverted | N5 premise (`['Forge'] == ['Forge', 'Forge']`), `test_bf1057_registry_aware_mentions.py:82` (repeats kept), N6 (case variants survive a string dedupe) |
| M10 | P-API-1: drop `"announce"` from the `Literal` | N8[announce], N10[announce] (`422 == 200`) |
| M11 | P-API-2: back to `thread_mode: str \| None = None` | N9 x2 (`200 == 422`) |
| M12 | P-API-1: `thread_mode: str = "discuss"` | N7 x5 (`200 == 422`) |
| M13 | P-API-1: default `"discuss"` -> `"inform"` | N11 (`'inform' == 'discuss'`) |
| M14 | P-API-1: add `"memory_query"` to the `Literal` | N7[memory_query], N9[memory_query] |

**Equivalent:** none known. M6 is listed for its T6 killer; T8 alone would not kill it. **Totals:** 14 to kill. Killers are predictions from the code read. One campaign of record on the overlay of section 6 against base `27469815374b`, recording the sha256 of `ward_room_router.py`, `api_models.py`, the new test file and `test_bf1056...py`; rerun only the mutants whose file differs. Test set: the new file, `tests/test_bf1056_thread_creation_responder_cap.py`, `tests/test_bf1057_registry_aware_mentions.py`.

## 8. What This Does NOT Change

- Phase 2 dispatch, BF-771/BF-815 accounting, BF-193 concurrency, the round counter (`ward_room_router.py:777-834`).
- The filters themselves, `is_direct_target`, BF-016a's mention-only rule, the earned-agency gates, the DM convergence gate, BF-201's post cap.
- `find_mentions` / `extract_mentions` and the mentions in the thread-created and post-created events.
- `WardRoomService.create_thread` / `update_thread`, the store, the `threads` schema; in-process callers that create `multi_agent`, `memory_query`, `announce` or `inform` threads.
- `default_discuss_responder_cap` (C1, the Captain's decision), AD-424's rank order (C4, deferred), the PATCH-before-delivery case (C6, dropped).
- The `?thread_mode=` filter of `GET /api/wardroom/activity` (a query filter; F6).
- No event type, config field, store or HXI file changes.

## 9. Acceptance Criteria

1. Section 6 applies to base `27469815374b`: every SEARCH once. After the build `git status` shows only the four files of section 6 (plus this prompt and the trackers in their own commits).
2. Red-first (the new file on the base `src`): 25 cases, 15 red at the assertions named in section 5, 10 green. `test_bf1056` with P-T56-1: 11 passed at base and head.
3. The focused command passes at `-n 0`.
4. The campaign kills M1-M14 (M6 by T6).
5. `uvx ruff check src/probos/ward_room_router.py src/probos/api_models.py tests/test_bf1072_ward_room_cap_mentions_mode.py tests/test_bf1056_thread_creation_responder_cap.py` is clean.
6. `python -P scripts/check_architecture_principles.py --check` and `python -P scripts/check_store_registry.py --check` report nothing new. Spans (from line numbers, `end_lineno - lineno + 1`; direct methods by `^    (async )?def `): `WardRoomRouter` `ward_room_router.py:69-1404` = 1336 lines / 31 methods at the base -> 1348 / 31 at the head (+0, +1, +4, +3, +2, +2 by pair); it is baselined at `docs/development/architecture-baseline.yaml:1037-1043` with triggers `lines` and `methods`, so no trigger is added. `CreateThreadRequest` 7 lines / 0 methods -> 7 / 0; `UpdateThreadRequest` 6 / 0 -> 6 / 0; the alias is module level. No `src` import is added.
7. Verify all changes comply with the Engineering Principles in `.github/copilot-instructions.md`.

**Focused command:**

```
d:/ProbOS/.venv/Scripts/python.exe -m pytest tests/test_bf1072_ward_room_cap_mentions_mode.py tests/test_bf1056_thread_creation_responder_cap.py tests/test_bf1057_registry_aware_mentions.py tests/test_ward_room_agents.py tests/test_api_wardroom.py tests/test_bf193_parallel_captain_dispatch.py tests/test_bf201_thread_post_cap.py tests/test_bf236_dispatch_dedup_gate.py tests/test_ad1343_agent_stop.py tests/test_ad1343_stop_seam_inventory.py tests/test_ad1343_seam_registry.py tests/test_ad1346_admission_shadow_routing.py tests/test_bf771_intent_authorization.py tests/test_bf810_811_consumers.py tests/test_bf190_bf191_route_evaluate.py tests/test_ad621_channel_visibility.py tests/test_ad616_router_hot_path.py tests/test_bf156_dm_delivery.py tests/test_bf157_mention_response.py tests/test_ad623_dm_convergence.py tests/test_promotion_post_identity.py tests/test_ad1360_s2b_entry_chains.py "tests/test_bf903_ward_room_scope.py::test_the_api_answers_a_visitor_refusal_with_403_and_the_reason" -q -n 0
```

Expected: 25 cases in the new file, all green; every other file at its base count, all green.

## 10. Verified Against Codebase (2026-12-15, `27469815374b`)

Grep tool (shown as `grep -n`), Read tool and Bash:

```
git rev-parse HEAD                              27469815374bbe059c36ec9166709e3537b17f7b
git diff --stat 20005080a7e6 HEAD -- ward_room_router.py api_models.py test_bf1056... routers/wardroom.py    (empty)
git ls-files --eol (router, api_models, test_bf1056, test_api_wardroom)    i/lf w/crlf
wc -l src/probos/ward_room_router.py            1404 (class WardRoomRouter from :69 to the last line)
grep -cE "^    (async )?def " ward_room_router.py   31
Read ward_room_router.py:1-150, 253-342, 359-388, 425-844, 966-1115
  69 class WardRoomRouter   72 _WARD_ROOM_COOLDOWN_SECONDS = 30   93 agent_stops=   143-144 _captain_delivery_done set
  253-255 update_cooldown   313-334 _post_stop_notice ("[System] {stopped.notice(callsign)}", callsign or id[:8])
  372-375 creation routed at once, post coalesced   488-494 thread_mode, inform returns   517-529 finders
  534-539 the cut   645-650 the call   656-667 signature/docstring   692-772 Phase 1 loop   699-706 stop
  729-732 cooldown   735 round   744 BF-236   772 eligible.append   774 if not eligible   783-814 Phase 2
  979-983 find_targets mention loop   986-987 BF-016a   1009-1035 department branch
  1067-1071 find_targets_for_agent mention loop   1089-1110 department branch
Read api_models.py:1-30, 200-244      8 from typing import Any, Literal   211-217 CreateThreadRequest   220-225 UpdateThreadRequest
Read routers/wardroom.py:270-331      278 create route (288 thread_mode=req.thread_mode)   318 PATCH route (322 model_dump(exclude_none=True))
Read ward_room/service.py:424-433     426-428 create_thread(channel_id, author_id, title, body, author_callsign, thread_mode, max_responders)
grep -n "thread_mode" src/probos/ward_room/   models.py:38 (comment lists 3 modes), threads.py:678 allowed keys, no value check
Read ward_room/threads.py:748-759     get_thread posts are dicts with author_id, body
grep -n "WARD_ROOM_POST_CREATED" ward_room/messages.py   280-288: post_id, thread_id, author_id, parent_id, author_callsign, mentions, cycle_id
Read config/ontology/communication.yaml:25-56   29 thread_modes: inform, discuss, action, announce
grep -n "def find_mentions" callsign_grammar.py   43-45 "repeats kept"
Read crew_profile.py:750-773          756 _callsign_to_type.get(callsign.lower())
Read crew_utils.py:69-76              is_crew_agent: _WARD_ROOM_CREW without ontology
Read agent_stop.py:147-150, 231-264, 298-308, 341-437, 519-527, 566-577
  406 issue_stop(agent_id, *, reason) -> StopIssued(record, already_stopped, durable)   402 refused_counts(stop_id)
  566-577 active_stop: only a real AgentStopService answers
Read types.py:108-139                 DispatchAdmission(admitted, route="", reason="")
grep -n "class AgentWorkConfig" config.py   3598; 3606 enabled: bool = False
grep -n "data_dir" api.py             441-447 _data_dir or data_dir -> model folders
grep -n "RequestValidationError|exception_handler(" src/probos/   api.py:224,244 (other types); audio.py, lessons.py local
Read tests/test_bf1056_thread_creation_responder_cap.py:1-228   T1-T8 as listed in section 4; 190-191 T6 docstring
Read tests/test_api_wardroom.py:1-60, 165-254    fixture pattern, 177-191 and 227-236 modes inform/discuss
Read tests/test_bf903_ward_room_scope.py:286-331   _api_runtime data_dir None; 321-324 create with no mode
Read tests/test_ad1360_s2b_entry_chains.py:170-181   CreateThreadRequest without thread_mode
Read tests/test_ward_room_agents.py:700-883   839-859 cap test asserts <= 2
Read tests/test_bf1057_registry_aware_mentions.py:300-324   306-314 capped work notice
Read tests/test_ad1343_agent_stop.py:180-204, 1040-1099   _service, _route keyword call
Read tests/fixtures/ad1343_seam_registry.py:85-111; grep SOURCE_ORDER -> test_ad1343_stop_seam_inventory.py:127-131
Read tests/test_bf190_bf191_route_evaluate.py:15-49; test_ad616_router_hot_path.py:15-39; test_ad621_channel_visibility.py:488-510
Read tests/test_bf157_mention_response.py:1-48; tests/test_bf156_dm_delivery.py:50-71
Read ui/src/components/wardroom/WardRoomThreadList.tsx:18-31; bridge/FullSystem.tsx:100-113; bridge/BridgeSystem.tsx:185-198
grep -n "WardRoomRouter" docs/development/architecture-baseline.yaml   1037-1043 triggers lines, methods (debt, AD-1270h)
grep -n "asyncio_mode|addopts" pyproject.toml   181 auto; 196 -n 16 --dist=loadfile
gh issue view 2143 --json body (section C)   gh issue view 2143 --comments (7722303623: the wave 3 plan and numbers)
```

## 11. Absence Verified (2026-12-15)

```
CLAIM: only routers/wardroom.py and api.py use the two api_models request classes in src; routers/threads.py's same-named classes carry no thread_mode
RUN:   Grep "CreateThreadRequest|UpdateThreadRequest" (repo, prompts excluded);  Grep -c "thread_mode" routers/threads.py
FOUND: src: routers/wardroom.py:13,14,278,318; routers/threads.py:64,73,252,375 (own classes); api_models.py:211,220; api.py:37
       tests: test_ad1360_s2b_entry_chains.py:22,175; test_ad794_auto_name.py:266-293 (routers.threads classes); test_bf1056...:191 (docstring)
       docs/trackers: decisions-era-4-evolution.md:730, PROGRESS.md:2173,2343, DECISIONS.md:7383 (history)
       routers/threads.py thread_mode: 0
HOLDS: yes

CLAIM: no HTTP client sends thread_mode to the create or PATCH route, except the tests listed in section 4
RUN:   Grep "wardroom/channels/[^\"']*threads|wardroom/threads/" (repo, prompts and ui excluded);  Grep "/threads`|wardroom/threads|method: 'PATCH'" ui/src (tests excluded);  Grep "thread_mode" ui/src
FOUND: tests/test_bf903_ward_room_scope.py:322 (no mode), tests/test_api_wardroom.py; docs and decision history only
       ui: WardRoomThreadList.tsx:21 (create, no mode); FullSystem.tsx:105, BridgeSystem.tsx:190 (PATCH {locked}); useStore.ts:2647 (GET);
       thread_mode in ui: FullSystem.tsx:19,94,173,176, WardRoomThreadList.tsx:60, types.ts:601 and three UI tests (all reads)
HOLDS: yes

CLAIM: no src path passes a caller-supplied thread_mode to create_thread or update_thread other than the two routes
RUN:   Grep "thread_mode\s*[=:]\s*[\"']|thread_mode\s*==|thread_mode in|thread_mode=\w" src/
FOUND: literals: agent_onboarding.py:557, crew_start.py:68, finalize.py:6754,6868, shutdown.py:1174 (announce/discuss); ward_room_router.py:1168,1315;
       counselor.py:2369, deliberation/protocol.py:111, drill_due_checker.py:403, ready_room/sessions.py:100, social_memory.py:77,104 (memory_query),
       multi_agent.py:92 (MULTI_AGENT_THREAD_MODE); variables: routers/wardroom.py:288 (req), :440-453 (the activity filter), threads.py internal
HOLDS: yes

CLAIM: nothing validates thread_mode below the API
RUN:   Grep "thread_mode" src/probos/ward_room/
FOUND: models.py:38,118; service.py:116-118 (migration), 405-433 (pass-through); threads.py:255-936 (SQL and dicts; 678 allowed keys); multi_agent.py
HOLDS: yes

CLAIM: no test calls a target finder or the router with one agent named twice
RUN:   grep -rEnI --include=*.py "@([A-Za-z]+)[ ,]+@\1\b|\[\"([A-Za-z]+)\", \"\2\"" tests src
FOUND: (mention-related hits only) test_bf1057_registry_aware_mentions.py:82 ("@Worf @Worf" -> ["Worf", "Worf"], the parser, kept);
       test_bf790_denial_is_not_silence.py:259 (a comment on /api/chat, another path); proactive.py:81,4738 (GROUP_CHAT syntax). Other hits are unrelated lists.
HOLDS: yes, for the two shapes searched (an adjacent "@X @X" and a literal ["x", "x"]); a repeat built at run time would not show here,
       and the focused command covers every file that drives the finders (section 4)

CLAIM: no test pins the cut's text, a router or api_models line number, or _route_to_agents' signature
RUN:   Grep "target_agent_ids\[:|thread_max_responders|Apply responder cap" src tests config docs scripts;  Grep "ward_room_router\.py:\d+|api_models\.py:\d+" tests;
       Grep "signature\(.*(_route_to_agents|WardRoomRouter)|model_fields\[.thread_mode|thread_mode.*annotation" tests
FOUND: src/probos/ward_room_router.py:534-539 only; nothing; nothing
HOLDS: yes

CLAIM: every source scan of the router is listed in section 4
RUN:   Grep "getsource\(WardRoomRouter|ward_room_router\.py.*read_text|\"ward_room_router\.py\"" tests
FOUND: test_ad616:25, test_ad621:496,508, test_bf157:13,20,45, test_bf156:56,68, test_bf190_bf191:26,34,42
HOLDS: yes

CLAIM: every direct caller of _route_to_agents is listed
RUN:   Grep "_route_to_agents" (repo, prompts excluded)
FOUND: src: ward_room_router.py:645,656; tests: test_ad1343_agent_stop.py:1078, test_ad1346_admission_shadow_routing.py:115, test_bf190_bf191 (getsource),
       test_bf193 (6), test_bf201 (6), test_bf236 (_route_args + 8), test_bf771:621, test_bf810_811:101; fixtures/ad1343_seam_registry.py:26,51,101,210; docs and history
HOLDS: yes

CLAIM: the new names are unused
RUN:   Grep "WardRoomThreadMode|responder_cap\b" src tests config ui/src
FOUND: only default_discuss_responder_cap (config, crew.py:317, tests) and test names containing "responder_cap"
HOLDS: yes

CLAIM: BF-1072 is unused
RUN:   Glob prompts/bf-1072*, tests/test_bf1072*;  git log --all --oneline -i --grep=BF-1072
FOUND: nothing; nothing
HOLDS: yes
```

**Not verified:** no test was run (by instruction). The red-first count and every killer in section 7 are predictions from the code read. `check_architecture_principles.py --check` and `check_store_registry.py --check` were not run (the bridge refuses them); the spans in section 9 come from line numbers, not an AST run. Whether `httpx.ASGITransport` with `create_app` over a spec'd runtime mock behaves as `TestClient` does in `test_api_wardroom.py` is inferred (probe 3). The vessel's stored thread modes were not read (probe 6).

## 12. Check again at build time (probes for the orchestrator)

1. `d:/ProbOS/.venv/Scripts/python.exe -c "import sys, probos; print(sys.version, probos.__file__)"` from the build worktree: 3.12 and the worktree's own `src`. Otherwise the run measures another tree.
2. Red-first: the new file on the base `src`: 15 failed, 10 passed, each red at section 5's assertion. N2 or N2b failing at the stop-notice line, N3 at its premise, or N7/N9 at the `loc` line means a premise is wrong: report it, do not adjust the test.
3. The API half alone on the head (`-k "api or creation_without"`): 11 passed. A 500 or an import-time folder under the working directory means the runtime mock needs `test_bf903`'s `_api_runtime` shape; switch to it and report.
4. `python -P scripts/check_architecture_principles.py --check` and `python -P scripts/check_store_registry.py --check` on the head: both clean. A new trigger on `WardRoomRouter` contradicts section 9.
5. `git diff` of BF-1073's head against this slice's head for `src/probos/ward_room_router.py`: no hunk of BF-1073 inside `route_event`, `_route_to_agents`, `find_targets` or `find_targets_for_agent`. An overlap means slice B must be rebased on this one before its review.
6. Optional, read-only, for the Captain's record: `SELECT thread_mode, COUNT(*) FROM threads GROUP BY thread_mode` on the vessel's `ward_room.db` under `%LOCALAPPDATA%\ProbOS\data`. Any mode outside the four plus `multi_agent` and `memory_query` is a row stored through the old API; it keeps routing uncapped on replies (F7).

## 13. Prior Art and Blind Spots

**Prior art.** None sought outside the repository: router slot accounting, mention dedupe and a request `Literal` are ProbOS plumbing with no outside analogue worth a search; `docs/research/reference-projects.md` not consulted for the same reason. Internal precedent applied: AD-424 (the cap, the modes), BF-1056 D1-D3 (the producer rule, which stands), BF-771/BF-815 (dispatch accounting), AD-1343 (stop notices), BF-1057 D1 (the parser keeps repeats), the ontology's `thread_modes`.

**Blind spots:**
- D2: a notice refused by the bus still uses its slot. F1.
- D3: a stopped named member's slot in a work notice goes to an unnamed peer. F5.
- Members visited before the cap is reached now receive AD-1346 shadow decisions and AD-1343 refusal counts that the old cut skipped; counts only, no routing effect.
- A stopped mention's `[System]` notice is routed like an agent post: it notifies the next member a second time (the notice is authored `system`) and spends one of the thread's agent rounds (found by review round 1; F8). This already happens in a thread with no cap on the base, because the notice is an `author_id="system"` post and `route_event` treats every author but the Captain as an agent (`ward_room_router.py:457-458`); with C2 the capped case now hands the slot on, so it shows there too, where the base's cut had given the slot to the stopped member and notified nobody. The Architect classified it as a defect that was already there, left out of this change on purpose (a general rule is a question across the thirteen Ward Room producers of `author_id="system"` posts, AgentWork's among them, and the router has no race-free marker for its own notice: `WardRoomService.create_post` emits the event before it returns, `ward_room/messages.py:280`).
- Rows stored through the old API with another mode keep routing uncapped on replies (probe 6, F7).
- A client that sent `"Discuss"`, `""` or another value now gets a 422 instead of a stored thread; enumeration finds no such client (section 11).
- The `/api/chat` duplicate-mention shape (BF-790's note, recorded on #1254) is another path and is not touched.

## 14. Rollout

**Commits** (explicit paths; never `git add -A`):
1. `#2143: the build prompt of wave 3 slice A: the Ward Room cap, repeated mentions and the thread mode (Refs #2143)` (this file).
2. `#2143: the Ward Room cap counts the notices that pass the filters, a repeated mention is one target, and the thread API takes the ontology's modes (Refs #2143)` (`src/probos/ward_room_router.py`, `src/probos/api_models.py`, `tests/test_bf1072_ward_room_cap_mentions_mode.py`, `tests/test_bf1056_thread_creation_responder_cap.py`).
3. `#2143: the tracker entries of wave 3 slice A (Refs #2143)`.

PROGRESS.md entry:
```
**BF-1072 (2026-12-15), #2143 C2 C3 C5 -- the Ward Room cap counts the notices that pass the router's filters, a repeated @mention is one target, and the thread API takes the ontology's modes.**
- **Cause.** `route_event` cut the target list to a discuss thread's `max_responders` before `_route_to_agents` applied the stop, cooldown, round and BF-236 filters, so a filtered target kept its slot and no other member took it (a Captain creation with cap 1 whose first target was on cooldown notified nobody). Both target finders appended each matched @mention with no membership check, so `@Forge @Forge` was two targets and two notices. `CreateThreadRequest.thread_mode` and `UpdateThreadRequest.thread_mode` were free strings, so any value was stored and, being neither `inform` nor `discuss`, routed to every target with no cap.
- **Change.** `_route_to_agents` takes a keyword-only `responder_cap` (0 is no cap) and ends its filter loop once that many notices have passed; `route_event` computes the cap as before and no longer cuts the list. Both finders skip an agent id already targeted. The two request models take `Literal["inform", "discuss", "action", "announce"]`, the ontology's modes (`config/ontology/communication.yaml`); another value gets a 422. Contract `prompts/bf-1072-ward-room-cap-duplicate-mention-thread-mode.md`.
- **The Captain sees.** A capped thread notifies up to its cap more often: a member on cooldown or stopped no longer leaves its slot empty (a stopped member still gets its stop notice). A name written twice gets one notice. A thread mode outside the four gets a 422 from the API; the HXI sends no mode, so its threads are unchanged. A stopped mention's `[System]` notice is still routed like an agent post, as it already was in a thread with no cap: the next member can be notified a second time and one of the thread's agent rounds is spent; with a cap this is now visible, because the slot is handed on (recorded as a follow-up).
- **Recorded, not done.** A notice the bus refuses still uses its slot (BF-771); in AD-1347's work notice a stopped named member's slot now passes to an unnamed peer (AgentWork is off by default); thread rows stored earlier with another mode are left as they are; the HXI's thread type lists neither `announce` nor `memory_query`; whether a `[System]` notice should wake agents at all (a question across the producers of `author_id="system"` posts).
- Tests `tests/test_bf1072_ward_room_cap_mentions_mode.py` (13 functions, 25 cases, new); one docstring in `tests/test_bf1056_thread_creation_responder_cap.py`.
```

DECISIONS.md entry:
```
### BF-1072 -- the Ward Room cap counts notices after the filters; a repeated @mention is one target; the thread API takes the ontology's modes (2026-12-15, #2143 C2 C3 C5)
- **The rule.** AD-424's cap of a discuss thread counts the notices that pass the filters of `_route_to_agents` (agent stop, DM exchange limit, cooldown, round, BF-236), and the loop stops when the count reaches it, so targets after that point are not visited. A capped creation or reply notifies min(cap, eligible); a stopped @mention takes no slot and still gets its stop notice. Both target finders keep one entry per agent id, and the @mentions in the thread-created event keep their shape. The Ward Room thread API accepts `inform`, `discuss`, `action` and `announce` on create and on PATCH and answers another value with 422. This replaces the "at most the cap" reading of BF-1056 D1; its producer rule stands. The routing of the router's own `[System]` notices is left out on purpose: a stopped mention's notice is routed as an agent post (already so in a thread with no cap, so the next member can be told a second time and one agent round is spent), and which `author_id="system"` posts should wake agents is a question across their thirteen Ward Room producers, recorded as a follow-up.
- **Why.** A slot held by a filtered target stayed empty, so a Captain creation could notify nobody. A repeated mention took two slots and sent two notices to one addressee. An unknown mode was stored and escaped the cap entirely. The ontology lists four modes; multi_agent and memory_query are created in process only.
- **Rejected.** Cutting the list after the filters in a second pass (it would visit, stop-notice and count members past the cap); deduplicating in the mention parser (it changes the event payload that BF-1057 pins with repeats kept); counting admitted dispatches (Phase 2 runs after the loop; recorded as a follow-up); validating the mode in `WardRoomService.create_thread` (in-process callers use multi_agent and memory_query); deriving the Literal from the ontology file at import (a file read for four stable values; a test reads the ontology instead); a marker that keeps the stop notice from being routed (the router has no race-free one, because the post-created event is emitted inside `create_post` before the post comes back; a field in the API or the event would widen a shared shape in this slice).
```

Public text check: the two entries and the three subjects are ASCII, hold none of the barred words in any form, and no subject carries an `AD-` or `BF-` token.

**The PR:** for example `#2143 wave 3 slice A: the Ward Room cap, repeated mentions and the thread mode` (no `BF-` token). Body: `Refs #2143`, the shared contract (the API's `thread_mode`) and its consumers (section 4), what it proves (section 5), the focused result, the red-first count, the campaign record, the gate receipt. C5 changes an API shape: the whole candidate gets a re-review, per the wave 3 plan.

## 15. Follow-ups (recorded, not filed)

- **F1 (P4).** A notice refused by the bus (BF-771 denial, BF-815 non-admission) still uses its slot. Counting admissions would need Phase 1 and Phase 2 merged into dispatch-until-admitted, which serializes Captain dispatch (BF-193).
- **F2 (P4).** `ui/src/store/types.ts:601` types a thread's mode as `'inform' | 'discuss' | 'action' | 'multi_agent'`; `announce` and `memory_query` threads exist (section 11). HXI lane.
- **F3 (P4).** `ward_room/models.py:38` comments the modes as `"inform" | "discuss" | "action"`.
- **F4 (recorded elsewhere).** `/api/chat` picks its branch on mention count, not distinct recipients (`test_bf790_denial_is_not_silence.py:257-272`, #1254); C3's router dedupe does not reach it.
- **F5 (P4).** D3: when AgentWork is enabled again, decide whether a work notice's slot should stay with the named members only (for example, cap the notice by naming, not by count).
- **F6 (P4).** The `?thread_mode=` query filter of `GET /api/wardroom/activity` takes any string (a filter, harmless).
- **F7 (P4).** Rows stored with a mode outside the six known values keep routing uncapped on replies; probe 6 measures whether any exist.
- **F8 (P3, ordinary reach, a defect that was already there; found by review round 1).** A stopped @mention's stop notice (`_post_stop_notice`, `ward_room_router.py:313-333`: `create_post(..., author_id="system", body="[System] ...")`) emits `ward_room_post_created`, which `route_event` routes like any agent-authored post (`is_agent_post = not is_captain and author_id != ""`, `:457-458`): it notifies the ambient agents again (the notice is authored `system`) and `_thread_rounds` advances (`:841-842`), so one of `max_agent_rounds` (3 in the tracked `config/system.yaml`, 5 as the model's own default) is spent before any crew reply. Measured with the real router, ward room and stop service of the test rig, `route_event` called on the thread-created event and then on the emitted post: **base source, cap 0, Forge stopped:** `[(laforge, captain)]` then `[(laforge, captain), (laforge, system), (tucker, system)]`, rounds 1; **base, cap 1, Forge stopped:** `[]`, then `[]`, rounds 0 (the base's cut gave the slot to the stopped member, which is C2); **head, cap 1, Forge stopped:** `[(laforge, captain)]` then `[(laforge, captain), (laforge, system)]`, rounds 1; **head, cap 0:** identical to the base. BF-239 may drop the second notice when the agent handles it; nothing refunds the round. Reach: a Captain stop in effect (AD-1343, set by hand), a thread that names the stopped member, and the first post of that `stop_id` in that thread (deduplicated, `:317-320`). The reviewer measured the capped case through the real emitter and consumer (2 accepted notices and 1 agent round, against 1 and 0 with nobody stopped) and flagged it a regression; the Architect's classification (the bridge, read-only, 2026-12-15): a defect that was already there, exposed in the capped case, P3, left out of this slice. Direction: decide which `author_id="system"` posts should wake agents, as its own contract. The producers, by an AST scan of `src` for calls that pass `author_id` equal to `"system"` directly or through a module constant (the reviewer's scan and the orchestrator's agree: 16 sites): 13 Ward Room posts, 10 `create_thread` and 3 `create_post`: `agent_onboarding.py:553`; `agent_work_runner.py:799`, `:814` and `:828` (AgentWork's notices: the runner's `SHIP_COMPUTER_ID` is `"system"`, `agent_work_runner.py:84`; the reviewer routed one through the real `_post` and the emitted post notified forge and spent a round); `cognitive/drill_due_checker.py:399`; `experience/commands/commands_autonomous.py:51` and `:110`; `startup/crew_start.py:64`; `startup/finalize.py:6750` and `:6861`; `startup/shutdown.py:1170`; and the router's own `ward_room_router.py:306` (BF-200's cap notices) and `:326` (the stop notice); and 3 chat-store `append_message` calls, which are not Ward Room posts: `cognitive/commands/mode_command.py:250`, `routers/agents.py:3108`, `routers/chat.py:558`. Of BF-200's cap notices, the agent-round-limit and thread-post-limit notices dispatch nobody on their routing pass (it meets the cap and returns); the DM exchange-limit notice does not (the reviewer's probe: no notice before, then one to forge and one round spent). The shadow decision at `:707` records `origin="agent"` and `origin_id="system"` for these posts today. Tests that touch these posts, for that contract to grep: the reviewer measured, with a guard that fails whenever `route_event` consumes a system-authored event, that `test_bf200_thread_cap_awareness.py`'s thread-post-limit notice, `test_bf201_thread_post_cap.py`'s post-cap notice, `test_ad1343_agent_stop.py`'s stopped-agent routing, `test_restart_announcements.py` and `test_ad1275_sink_side_composition.py` pass with zero consumer calls, so they protect producers, storage or composition and not routing; the four AD-1346 census files (`test_ad1346_admission_egress_census.py`, `test_ad1346_admission_file_write_census.py`, `test_ad1346_admission_store_family_census.py`, `test_ad1346_admission_store_census.py`) contain no router calls; the test that asserts the routing of a system-authored thread is `tests/test_ad628i_drill_due_checker.py:534-550`. No test of this slice pins the second notice.

## Revision 1 (2026-12-15, build time, by the orchestrator: the measured results; no design change)

- The oracle applies section 6 to the head of wave 2 (`197162cbee41`, the same source as the stacked head) as 10 edits in 4 files; every SEARCH occurs once.
- Red-first (the test edits on the base `src`): 15 failed, 10 passed of 25 in the new file: the red cases are N1, N2, N2b, N3, N5, N5b, N6 (both finders), N7 (all five modes) and N9 (both modes); the green controls are N4, N8 (four modes), N10 (four modes) and N11. `tests/test_bf1056_thread_creation_responder_cap.py` with P-T56-1 gives 11 passed at the base and at the head. All 25 pass at the head.
- The campaign: control 81 cases over three files (the new file, `test_bf1056` and `test_bf1057_registry_aware_mentions.py`); M1 to M14 are all killed, and every named killer failed (M6 by T6).
- The focused command passes: its 22 files give 350 passed, and its one node, `tests/test_bf903_ward_room_scope.py::test_the_api_answers_a_visitor_refusal_with_403_and_the_reason`, run on its own gives 1 passed.
- Static checks (the bridge refused them during drafting), on the cumulative tree of the three wave 3 slices: the architecture check prints `srp-size=93, layer-import=0, db-connect=30, unowned-task=13` and the store registry check `declarations=29, store modules=75, undeclared=46, baselined=46`, as at the parent; the unused-name check reports no new finding.
- Probe 5 holds: slice B's one router hunk (`_extract_recreation_commands`) lies outside every function this slice edits; the stack lays this slice first.

## Revision 2 (2026-12-15, by the orchestrator, after review round 1: one finding classified and recorded; no design change)

1. **R1 (reviewer F1: P2, ordinary reach, flagged a regression).** A stopped mention's `[System]` notice is routed like an agent post: with a cap of 1 and Forge stopped, LaForge is notified at creation (C2's purpose) and again by the notice's own routing pass, and one agent round is spent. The orchestrator's probe shows the same on the base for a thread with no cap (LaForge a second time, Tucker, one round), so the base's capped case had hidden it only because its cut gave the slot to the stopped member and notified nobody (the C2 defect). **Decided by the Architect through the bridge (a read-only consult, 2026-12-15 05:20Z; recorded by the orchestrator, so the Captain can overrule it): a defect that was already there and that this slice exposes in the capped case, not a regression of its logic; P3; record it as follow-up F8, change no code, state the consequence in the PROGRESS and DECISIONS entries and in section 13; no marker can keep the notice from being routed without racing `create_post`'s event or widening a shared shape; no test pins the second notice.** Inside the delegated envelope. Text changed: section 13 (a blind spot), the PROGRESS entry ("The Captain sees", "Recorded, not done"), the DECISIONS entry ("The rule", "Rejected"), section 15 (F8).
2. **Review consequence.** The repair is text only and no shared shape moves, so round 2 is a delta review.

**Unchanged:** section 6's `src` block, every test change, the mutation table, the acceptance criteria and the numbers of Revision 1.

## Revision 3 (2026-12-15, by the orchestrator, after review round 2: four claims of the F8 text and one measurement line corrected; no design change)

1. **R2-1 (P3).** F8 listed twelve producers of `author_id="system"` posts and said AgentWork's notices were not among them (the list came from a search for the literal `"system"`, which cannot see a post that names the author through a constant). The runner's `SHIP_COMPUTER_ID` is `"system"` (`agent_work_runner.py:84`): an AST scan of `src` for calls that pass `author_id` equal to `"system"` directly or through a module constant finds 16 calls, 13 Ward Room posts (AgentWork's three included) and 3 chat-store `append_message` calls; the reviewer routed an AgentWork post through the real `_post`, and the emitted post notified forge and spent a round. Section 13, the DECISIONS entry and F8 now say thirteen Ward Room producers, AgentWork's among them.
2. **R2-2 (P3).** F8 called BF-200's cap notices self-limiting. The agent-round-limit and thread-post-limit notices are (their routing pass meets the cap and returns); the DM exchange-limit notice is not (no notice before, then one to forge and one round spent). Corrected.
3. **R2-3 (P3).** F8 said the shadow decision at `ward_room_router.py:707` records `origin="system"`; it records `origin="agent"` and `origin_id="system"`. Corrected.
4. **R2-4 (P3).** F8 listed tests as pinning today's routing of system posts. A guard that fails whenever `route_event` consumes a system-authored event passed five of them (BF-200's thread-post-limit notice, BF-201's post-cap notice, AD-1343's stopped-agent routing, the startup announcement, AD-1275's system row) with zero consumer calls, and the four AD-1346 census files contain no router calls: they protect producers, storage or composition. The test that asserts the routing of a system-authored thread is `tests/test_ad628i_drill_due_checker.py:534-550`. F8 now says so.
5. **Round limit.** F8 said `max_agent_rounds` is 3 by default; it is 3 in the tracked `config/system.yaml` (`:905`) and 5 as the model's own default (`config_models/crew.py:314`). F8 now says both.
6. **Revision 1's focused-command line (found by the orchestrator while measuring wave 4, not by the reviewer).** The prep script's file pattern stops at a quoted argument, so the 22 files were counted and the `test_bf903` node after them was not run in the first measurement. The 22 files give 350 passed; the node, run on its own, gives 1 passed. Revision 1 and the commit message now say so.

The reviewer confirmed the classification of Revision 2 by execution (base with no cap: LaForge and Tucker again and one round; base with cap 1: nobody; head with cap 1: LaForge again and one round; head with no cap: as the base): a defect that was already there, exposed by the capped path, P3, ordinary reach.

**Unchanged:** section 6's `src` block, every test change, the mutation table, the acceptance criteria and the numbers of Revision 1.
